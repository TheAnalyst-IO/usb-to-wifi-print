import io
import socket
import base64
import ipaddress
from typing import List, Tuple
import qrcode
from app.config import SERVER_PORT

def get_local_ip_addresses() -> List[str]:
    """
    Discovers all non-loopback IPv4 addresses assigned to this host.
    """
    ip_list = []
    
    # Primary method: connect UDP socket to public DNS to find route
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(0.5)
        # Doesn't actually send packets over the wire
        s.connect(("8.8.8.8", 80))
        primary_ip = s.getsockname()[0]
        s.close()
        if primary_ip and primary_ip not in ip_list:
            ip_list.append(primary_ip)
    except Exception:
        pass

    # Secondary method: gethostbyname_ex
    try:
        hostname = socket.gethostname()
        for ip in socket.gethostbyname_ex(hostname)[2]:
            if not ip.startswith("127.") and ip not in ip_list:
                ip_list.append(ip)
    except Exception:
        pass

    if not ip_list:
        ip_list.append("127.0.0.1")

    return ip_list

def get_primary_ip() -> str:
    """Returns the most likely Wi-Fi / LAN IP address."""
    ips = get_local_ip_addresses()
    # Prioritize 192.168.x.x or 10.x.x.x or 172.x.x.x
    for ip in ips:
        if ip.startswith(("192.168.", "10.", "172.")):
            return ip
    return ips[0]

def get_server_url(port: int = SERVER_PORT) -> str:
    """Returns the fully qualified HTTP URL accessible on the LAN."""
    ip = get_primary_ip()
    return f"http://{ip}:{port}"

def generate_qr_code_data_url(url: str) -> str:
    """Generates a PNG QR code encoded as a Base64 data URI."""
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=3,
    )
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0f172a", back_color="#ffffff")
    
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("utf-8")
    return f"data:image/png;base64,{b64}"

def get_terminal_qr_code(url: str) -> str:
    """Generates an ASCII QR code string for Windows console printing."""
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=1,
        border=1,
    )
    qr.add_data(url)
    qr.make(fit=True)
    f = io.StringIO()
    qr.print_ascii(out=f, invert=True)
    return f.getvalue()

def is_private_ip(ip_str: str) -> bool:
    """Checks whether an IP address belongs to RFC 1918 private / loopback ranges."""
    if not ip_str:
        return True
    try:
        # Handle IPv6 mapped IPv4 or local loopback or test client
        if ip_str in ("::1", "localhost", "127.0.0.1", "testclient"):
            return True
        if ip_str.startswith("::ffff:"):
            ip_str = ip_str.replace("::ffff:", "")
        ip_obj = ipaddress.ip_address(ip_str)
        return ip_obj.is_private or ip_obj.is_loopback
    except ValueError:
        return False
