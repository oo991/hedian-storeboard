"""Reader for self-operated restaurant applications with client_credentials access."""
import base64
import hashlib
import json
import os
import time
import uuid
from decimal import Decimal, InvalidOperation
from urllib import error, request


class SyncError(ValueError):
    """A short operator-facing message without order data or credentials."""


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


STATUS = {"pending":"未生效", "unprocessed":"待处理", "refunding":"退单处理中",
          "valid":"已接单", "invalid":"无效订单", "settled":"已完成"}
REFUND = {"noRefund":"未申请退单", "applied":"已申请退单", "rejected":"店铺已拒绝",
          "arbitrating":"仲裁中", "failed":"退单失败", "successful":"退单成功"}


def cents(value):
    if value is None:
        return None
    try:
        amount = Decimal(str(value)) * 100
        if not amount.is_finite() or amount < 0 or amount != amount.to_integral_value() or amount > 2**53-1:
            raise ValueError()
        return int(amount)
    except (ValueError, InvalidOperation):
        raise SyncError("实付金额格式与平台定义不符") from None


def normalize(item, shop):
    if not isinstance(item, dict) or str(item.get("shopId", "")) != shop:
        raise SyncError("请核对订单所属门店与授权门店编号")
    oid = item.get("id")
    if type(oid) not in (str, int) or not str(oid).strip():
        raise SyncError("订单缺少有效的平台编号")
    return dict(id=str(oid), paid=cents(item.get("totalPrice")), status=STATUS.get(item.get("status")),
                refund_status=REFUND.get(item.get("refundStatus")))


class Eleme:
    def __init__(self, key, secret, sandbox):
        self.key, self.secret = key, secret
        self.host = "https://open-api-sandbox.shop.ele.me" if sandbox else "https://open-api.shop.ele.me"
        self.token = {}
        self.expires = 0
        self.http = request.build_opener(NoRedirect())

    def post(self, path, body, headers):
        req = request.Request(self.host + path, data=body, headers=headers, method="POST")
        try:
            with self.http.open(req, timeout=20) as response:
                payload = json.load(response, parse_float=Decimal)
        except error.HTTPError as exc:
            if exc.code in (401,403):
                self.expires = 0
                raise SyncError("授权未生效或已失效，请检查应用和门店权限") from None
            if exc.code == 429:
                raise SyncError("达到平台调用频率限制，下轮自动重试") from None
            raise SyncError(f"平台返回 HTTP {exc.code}，下轮自动重试") from None
        if not isinstance(payload, dict):
            raise SyncError("平台响应格式与接口文档不符")
        return payload

    def orders_page(self, params):
        if time.monotonic() >= self.expires:
            auth = base64.b64encode(f"{self.key}:{self.secret}".encode()).decode()
            self.token = self.post("/token", b"grant_type=client_credentials",
                                   {"Authorization":"Basic "+auth, "Content-Type":"application/x-www-form-urlencoded"})
            if not self.token.get("access_token"):
                raise SyncError("未取得访问令牌，请核对应用授权类型")
            self.expires = time.monotonic() + max(0, int(self.token.get("expires_in",0))-90)
        action = "eleme.order.getAllOrders"
        token = self.token["access_token"]
        metas = {"app_key":self.key, "timestamp":int(time.time())}
        parts = sorted(k+"="+json.dumps(v,ensure_ascii=False) for k,v in (metas | params).items())
        signature = hashlib.md5((action+token+"".join(parts)+self.secret).encode()).hexdigest().upper()
        message = dict(action=action, token=token, nop="1.0.0", metas=metas, params=params,
                       id=uuid.uuid4().hex.upper()+"|"+str(time.time_ns()//1_000_000), signature=signature)
        result = self.post("/api/v1", json.dumps(message).encode(), {
            "Content-Type":"application/json", "C_token":json.dumps({"u_token":self.token.get("c_token","")})})
        if result.get("error"):
            self.expires = 0
            raise SyncError("平台拒绝订单查询，请检查应用权限、门店绑定和调用额度")
        return result.get("result")

    def read_day(self, shop, day):
        records = {}
        for page in range(1,101):
            result = self.orders_page(dict(shopId=int(shop), pageNo=page, pageSize=50, date=day.isoformat()))
            if not isinstance(result,dict) or not isinstance(result.get("list"),list) or type(result.get("total")) is not int:
                raise SyncError("订单分页响应缺少 list 或 total")
            total, batch = result["total"], result["list"]
            if total < 0 or total > 5000 or len(batch)>50:
                raise SyncError("订单数量超出分页边界，请核对平台额度")
            for item in batch:
                row = normalize(item, shop)
                records[row["id"]] = row
            if len(records) == total:
                return list(records.values())
            if len(batch)<50:
                break
        raise SyncError("分页结果与平台总数不一致，下轮将重新查询")


def configured_client():
    return Eleme(os.environ["ELEME_KEY"], os.environ["ELEME_SECRET"], os.getenv("ELEME_SANDBOX")=="1")
