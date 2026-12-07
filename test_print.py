"""
Canon PIXMA G2010 Print Diagnostic & Calibration Tool
Usage:
    python test_print.py             (Inspect system, spooler, and printers)
    python test_print.py --test-page (Send high-resolution test calibration sheet)
"""

import sys
import argparse
from app.printer_service import PrinterService
from app.network_info import get_primary_ip, get_server_url

def main():
    parser = argparse.ArgumentParser(description="Canon PIXMA G2010 Diagnostic Tool")
    parser.add_argument("--test-page", action="store_true", help="Print test calibration page")
    parser.add_argument("--printer", type=str, default=None, help="Target printer name (defaults to Canon or system default)")
    args = parser.parse_args()

    print("=================================================================")
    print("   CANON PIXMA G2010 WIRELESS PRINT SERVER — DIAGNOSTICS")
    print("=================================================================\n")

    # 1. Network Information
    ip = get_primary_ip()
    url = get_server_url()
    print(f"[*] Local Host IPv4: {ip}")
    print(f"[*] Web Server URL:  {url}")
    print()

    # 2. Discover Printers
    print("[*] Enumerating Windows Print Spooler Printers...")
    discovery = PrinterService.list_printers()
    printers = discovery["printers"]
    default_p = discovery["default_printer"]
    canon_detected = discovery["canon_detected"]
    canon_name = discovery["canon_printer_name"]

    print(f"    Total Printers Found: {len(printers)}")
    print(f"    System Default:       {default_p}\n")

    for idx, p in enumerate(printers, start=1):
        tag = ""
        if p["is_canon"]:
            tag += " [TARGET CANON PIXMA G2010]"
        if p["is_default"]:
            tag += " [DEFAULT]"

        print(f"  {idx}. {p['name']}{tag}")
        print(f"     Driver: {p['driver']}")
        print(f"     Port:   {p['port']}")
        print(f"     Status: {p['status_text']}")
        print(f"     Jobs:   {p['job_count']} active")
        print()

    if canon_detected:
        print(f"[+] SUCCESS: Canon PIXMA G2010 detected as '{canon_name}'.")
    else:
        print("[!] NOTICE: Canon PIXMA G2010 is not currently detected.")
        print("    If you intend to print physically to your Canon G2010:")
        print("    1. Plug the USB cable into your Windows laptop.")
        print("    2. Turn ON the Canon G2010 printer power button.")
        print("    3. Wait 5 seconds and rerun this script.")
        print()

    # Determine target printer for test print
    target = args.printer
    if not target:
        if canon_detected:
            target = canon_name
        else:
            target = default_p

    if args.test_page:
        if not target:
            print("[-] Error: No printer available to print test page.")
            sys.exit(1)

        print(f"\n[*] Sending test calibration page to '{target}'...")
        try:
            result = PrinterService.print_test_page(printer_name=target)
            print("[+] Test Page Submitted Successfully!")
            print(f"    Job ID:      {result.get('job_id')}")
            print(f"    Total Pages: {result.get('total_pages')}")
            print(f"    Message:     {result.get('message')}")
        except Exception as e:
            print(f"[-] Test print failed: {e}")
            sys.exit(1)
    else:
        print("To print a test calibration page, run:")
        print(f"    python test_print.py --test-page")
        if target:
            print(f"    (will target '{target}')")

if __name__ == "__main__":
    main()
