"""The desktop can issue single-use QR invitations for this session."""

import secrets, time, threading, io, socket, ipaddress
from http.cookies import SimpleCookie, CookieError
import qrcode


class Pairing:
    def __init__(self):
        self.guard = threading.Lock()
        self.session = secrets.token_urlsafe(32)
        self.ticket = None
        self.deadline = 0

    def issue(self, address):
        with self.guard:
            self.ticket = secrets.token_urlsafe(24)
            self.deadline = time.monotonic() + 120
            png = io.BytesIO()
            qrcode.make("http://" + address + "/#" + self.ticket, box_size=5).save(
                png, format="PNG"
            )
            return png.getvalue()

    def redeem(self, value):
        with self.guard:
            if (
                self.ticket
                and time.monotonic() < self.deadline
                and isinstance(value, str)
                and value.isascii()
                and secrets.compare_digest(self.ticket, value)
            ):
                self.ticket = None
                return self.session

    def valid(self, cookie):
        try:
            token = SimpleCookie(cookie).get("ph4")
            return (
                token
                and token.value.isascii()
                and secrets.compare_digest(token.value, self.session)
            )
        except CookieError:
            return False


def addresses():
    nets = [
        ipaddress.ip_network(n)
        for n in ("192.168.0.0/16", "10.0.0.0/8", "172.16.0.0/12")
    ]
    try:
        ips = socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError:
        return []
    return list(
        dict.fromkeys(ip for n in nets for ip in ips if ipaddress.ip_address(ip) in n)
    )
