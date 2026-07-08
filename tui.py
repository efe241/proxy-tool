import threading
import time
import json
import re
import socket
import os
import concurrent.futures
import requests
import bs4

# Rich TUI Imports
from rich.console import Console
from rich.live import Live
from rich.layout import Layout
from rich.panel import Panel
from rich.table import Table
from rich.progress import Progress, BarColumn, TextColumn, TimeRemainingColumn
from rich.align import Align
from rich.text import Text
from rich.spinner import Spinner

console = Console()

# Global state for TUI updates
stats = {
    "status": "idle",
    "total": 0,
    "checked": 0,
    "working_http": 0,
    "working_socks4": 0,
    "working_socks5": 0,
    "dead": 0,
    "speed": 0,
    "working_list": [],
    "logs": []
}

state_lock = threading.Lock()
stop_event = threading.Event()

RAW_SOURCES = {
    "http": [
        "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/http.txt",
        "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/http.txt",
        "https://api.proxyscrape.com/v2/?request=displayproxies&protocol=http&timeout=10000&country=all&ssl=all&anonymity=all",
        "https://raw.githubusercontent.com/roosterkid/openproxylist/main/HTTPS_RAW.txt",
        "https://raw.githubusercontent.com/ShiftyTR/Proxy-List/master/http.txt",
        "https://raw.githubusercontent.com/ShiftyTR/Proxy-List/master/https.txt",
        "https://raw.githubusercontent.com/mmpx12/proxy-list/master/http.txt",
        "https://raw.githubusercontent.com/mmpx12/proxy-list/master/https.txt",
        "https://raw.githubusercontent.com/Zaeem20/FREE_PROXIES_LIST/master/http.txt",
        "https://raw.githubusercontent.com/MuRongPanda/MiMoProxy/master/http.txt",
        "https://raw.githubusercontent.com/prxchk/proxy-list/main/http.txt",
        "https://raw.githubusercontent.com/rdavydov/proxy-list/main/proxies/http.txt",
        "https://raw.githubusercontent.com/vakhov/fresh-proxy-list/master/http.txt",
        "https://raw.githubusercontent.com/officialputuid/lucasvm-proxy-list/master/http.txt",
        "https://proxyspace.pro/http.txt",
        "https://proxyspace.pro/https.txt",
        "https://www.proxy-list.download/api/v1/get?type=http",
        "https://www.proxy-list.download/api/v1/get?type=https"
    ],
    "socks4": [
        "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/socks4.txt",
        "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/socks4.txt",
        "https://api.proxyscrape.com/v2/?request=displayproxies&protocol=socks4&timeout=10000&country=all",
        "https://raw.githubusercontent.com/roosterkid/openproxylist/main/SOCKS4_RAW.txt",
        "https://raw.githubusercontent.com/ShiftyTR/Proxy-List/master/socks4.txt",
        "https://raw.githubusercontent.com/mmpx12/proxy-list/master/socks4.txt",
        "https://raw.githubusercontent.com/Zaeem20/FREE_PROXIES_LIST/master/socks4.txt",
        "https://raw.githubusercontent.com/MuRongPanda/MiMoProxy/master/socks4.txt",
        "https://raw.githubusercontent.com/prxchk/proxy-list/main/socks4.txt",
        "https://raw.githubusercontent.com/rdavydov/proxy-list/main/proxies/socks4.txt",
        "https://raw.githubusercontent.com/vakhov/fresh-proxy-list/master/socks4.txt",
        "https://raw.githubusercontent.com/officialputuid/lucasvm-proxy-list/master/socks4.txt",
        "https://proxyspace.pro/socks4.txt",
        "https://www.proxy-list.download/api/v1/get?type=socks4"
    ],
    "socks5": [
        "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/socks5.txt",
        "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/socks5.txt",
        "https://api.proxyscrape.com/v2/?request=displayproxies&protocol=socks5&timeout=10000&country=all",
        "https://raw.githubusercontent.com/roosterkid/openproxylist/main/SOCKS5_RAW.txt",
        "https://raw.githubusercontent.com/hookzof/socks5_list/master/proxy.txt",
        "https://raw.githubusercontent.com/ShiftyTR/Proxy-List/master/socks5.txt",
        "https://raw.githubusercontent.com/mmpx12/proxy-list/master/socks5.txt",
        "https://raw.githubusercontent.com/Zaeem20/FREE_PROXIES_LIST/master/socks5.txt",
        "https://raw.githubusercontent.com/MuRongPanda/MiMoProxy/master/socks5.txt",
        "https://raw.githubusercontent.com/prxchk/proxy-list/main/socks5.txt",
        "https://raw.githubusercontent.com/rdavydov/proxy-list/main/proxies/socks5.txt",
        "https://raw.githubusercontent.com/vakhov/fresh-proxy-list/master/socks5.txt",
        "https://raw.githubusercontent.com/officialputuid/lucasvm-proxy-list/master/socks5.txt",
        "https://proxyspace.pro/socks5.txt",
        "https://www.proxy-list.download/api/v1/get?type=socks5"
    ],
    "mixed": [
        "https://spys.me/proxy.txt",
        "https://raw.githubusercontent.com/clarketm/proxy-list/master/proxy-list-raw.txt",
        "https://raw.githubusercontent.com/sunny9577/proxy-scraper/master/proxies.txt"
    ]
}

HTML_SOURCES = {
    "http": [
        "https://free-proxy-list.net/",
        "https://www.us-proxy.org/",
        "https://free-proxy-list.net/uk-proxy.html",
        "https://sslproxies.org/",
        "https://free-proxy-list.net/anonymous-proxy.html"
    ],
    "socks": [
        "https://www.socks-proxy.net/"
    ]
}

def add_log(msg):
    timestamp = time.strftime("%H:%M:%S")
    formatted_msg = f"[{timestamp}] {msg}"
    with state_lock:
        stats["logs"].append(formatted_msg)
        if len(stats["logs"]) > 50:
            stats["logs"].pop(0)

def scrape_raw_url(proto, url, all_proxies, lock, headers):
    if stop_event.is_set():
        return
    try:
        domain = url.split('/')[2]
        r = requests.get(url, headers=headers, timeout=8)
        if r.status_code == 200:
            matches = re.findall(r'(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}):(\d{1,5})', r.text)
            count = 0
            with lock:
                for ip, port in matches:
                    proxy_key = f"{ip}:{port}"
                    if proxy_key not in all_proxies:
                        all_proxies[proxy_key] = proto
                        count += 1
            add_log(f"Scraped {count} candidate {proto.upper()} proxies from {domain}")
    except Exception as e:
        add_log(f"Failed to scrape raw {url[:30]}...: {str(e)}")

def scrape_html_url(proto_candidate, url, all_proxies, lock, headers):
    if stop_event.is_set():
        return
    try:
        domain = url.split('/')[2]
        r = requests.get(url, headers=headers, timeout=8)
        if r.status_code == 200:
            soup = bs4.BeautifulSoup(r.text, 'lxml')
            tables = soup.find_all('table')
            count = 0
            with lock:
                for table in tables:
                    rows = table.find_all('tr')
                    for row in rows:
                        cols = row.find_all(['td', 'th'])
                        if len(cols) >= 2:
                            ip = cols[0].text.strip()
                            port = cols[1].text.strip()
                            if re.match(r'^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$', ip) and re.match(r'^\d{1,5}$', port):
                                proxy_key = f"{ip}:{port}"
                                if proxy_key not in all_proxies:
                                    proto = proto_candidate
                                    if len(cols) >= 5:
                                        version_text = cols[4].text.strip().lower()
                                        if 'socks4' in version_text:
                                            proto = 'socks4'
                                        elif 'socks5' in version_text:
                                            proto = 'socks5'
                                    all_proxies[proxy_key] = proto
                                    count += 1
            add_log(f"Scraped {count} proxies from HTML table on {domain}")
    except Exception as e:
        add_log(f"Failed to scrape HTML {url[:30]}...: {str(e)}")

def scrape_all_sources_parallel():
    all_proxies = {}
    lock = threading.Lock()
    add_log("Starting parallel proxy list scraping from raw & HTML sources...")
    
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    }
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=15) as executor:
        futures = []
        for proto, urls in RAW_SOURCES.items():
            for url in urls:
                futures.append(executor.submit(scrape_raw_url, proto, url, all_proxies, lock, headers))
        for proto, urls in HTML_SOURCES.items():
            for url in urls:
                futures.append(executor.submit(scrape_html_url, proto, url, all_proxies, lock, headers))
                
        concurrent.futures.wait(futures)
        
    add_log(f"Scraping completed! Found {len(all_proxies)} unique proxy candidates in total.")
    return all_proxies

def check_single_proxy(ip, port, candidate_type, timeout):
    if stop_event.is_set():
        return None

    if candidate_type == "socks":
        protocols_to_test = ["socks5", "socks4"]
    elif candidate_type in ["http", "socks4", "socks5"]:
        protocols_to_test = [candidate_type]
        other_protos = [p for p in ["http", "socks5", "socks4"] if p != candidate_type]
        protocols_to_test.extend(other_protos)
    else:
        protocols_to_test = ["http", "socks5", "socks4"]
    
    # Fast TCP check to filter out dead ports
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(1.2)
        s.connect((ip, int(port)))
        s.close()
    except Exception:
        return None

    verified_proto = None
    latency = 9999
    
    for proto in protocols_to_test:
        if stop_event.is_set():
            return None
        proxy_url = f"{proto}://{ip}:{port}"
        proxies = {
            "http": proxy_url,
            "https": proxy_url
        }
        try:
            start_time = time.time()
            r = requests.get("http://clients3.google.com/generate_204", proxies=proxies, timeout=timeout)
            if r.status_code == 204:
                latency = int((time.time() - start_time) * 1000)
                verified_proto = proto
                break
        except Exception:
            pass
            
    if not verified_proto:
        return None  # Dead

    country = "Unknown"
    country_code = "UN"
    isp = "Unknown"
    city = "Unknown"
    
    try:
        proxy_url = f"{verified_proto}://{ip}:{port}"
        proxies = {
            "http": proxy_url,
            "https": proxy_url
        }
        r = requests.get("http://ip-api.com/json", proxies=proxies, timeout=2.5)
        if r.status_code == 200:
            data = r.json()
            if data.get("status") == "success":
                country = data.get("country", "Unknown")
                country_code = data.get("countryCode", "UN")
                isp = data.get("isp", "Unknown")
                city = data.get("city", "Unknown")
    except Exception:
        pass  # Keep verified status anyway

    return {
        "ip": ip,
        "port": port,
        "protocol": verified_proto,
        "latency": latency,
        "country": country,
        "country_code": country_code,
        "isp": isp,
        "city": city
    }

def save_proxies_to_file():
    with state_lock:
        working_list = list(stats["working_list"])
        
    grouped = {
        "http": [],
        "socks4": [],
        "socks5": []
    }
    
    for p in working_list:
        grouped[p["protocol"]].append({
            "ip": p["ip"],
            "port": p["port"],
            "latency": p["latency"],
            "country": p["country"],
            "country_code": p["country_code"],
            "isp": p["isp"],
            "city": p["city"]
        })
        
    output = {
        "last_updated": time.strftime("%Y-%m-%d %H:%M:%S"),
        "summary": {
            "total_working": len(working_list),
            "http": len(grouped["http"]),
            "socks4": len(grouped["socks4"]),
            "socks5": len(grouped["socks5"])
        },
        "proxies": grouped
    }
    
    try:
        with open("proxies.json", "w", encoding="utf-8") as f:
            json.dump(output, f, indent=4, ensure_ascii=False)
            
        for proto in ["http", "socks4", "socks5"]:
            with open(f"{proto}.txt", "w", encoding="utf-8") as f:
                for p in grouped[proto]:
                    f.write(f"{p['ip']}:{p['port']}\n")
                    
        add_log("Saved proxies to proxies.json, http.txt, socks4.txt, socks5.txt.")
    except Exception as e:
        add_log(f"Error saving proxies: {str(e)}")

def build_tui_layout():
    # Setup standard Rich layout structure
    layout = Layout()
    layout.split_column(
        Layout(name="header", size=3),
        Layout(name="body", ratio=1),
        Layout(name="footer", size=10)
    )
    
    # Split middle row
    layout["body"].split_row(
        Layout(name="stats", ratio=1),
        Layout(name="logs", ratio=1)
    )
    
    # Glowing/pulsing color for header panel border
    colors = ["bold blue", "bold magenta", "bold cyan", "bold green", "bold yellow"]
    current_color = colors[int(time.time() * 2) % len(colors)]

    # Header panel
    header_text = Text.assemble(
        ("🛡️  ", "bold green"),
        ("PROXY TOOL TUI", "bold white"),
        ("  |  Advanced Scraper & Multi-protocol Checker", "dim italic white")
    )
    layout["header"].update(Panel(Align.center(header_text, vertical="middle"), style=current_color))
    
    # Stats panel content
    with state_lock:
        status = stats["status"].upper()
        total = stats["total"]
        checked = stats["checked"]
        w_http = stats["working_http"]
        w_socks4 = stats["working_socks4"]
        w_socks5 = stats["working_socks5"]
        w_total = w_http + w_socks4 + w_socks5
        dead = stats["dead"]
        speed = stats["speed"]
        
    stats_table = Table.grid(expand=True, padding=(0, 2))
    stats_table.add_column("Key", style="bold cyan")
    stats_table.add_column("Value", style="bold white")
    
    # Live Spinner animations for active states
    if status == "CHECKING":
        status_display = Spinner("dots", text="[bold green]CHECKING...[/]", style="bold green")
    elif status == "SCRAPING":
        status_display = Spinner("bouncingBar", text="[bold cyan]SCRAPING...[/]", style="bold cyan")
    elif status == "COMPLETED":
        status_display = "[bold green]COMPLETED ✓[/]"
    elif status == "STOPPED":
        status_display = "[bold red]STOPPED 🛑[/]"
    else:
        status_display = "[bold white]IDLE[/]"
        
    stats_table.add_row("Status:", status_display)
    stats_table.add_row("Unique Candidates:", f"{total}")
    stats_table.add_row("Checked Proxies:", f"{checked}/{total}")
    stats_table.add_row("Checking Speed:", f"{speed} checks/s")
    stats_table.add_row("Active HTTP:", f"[bold cyan]{w_http}[/]")
    stats_table.add_row("Active SOCKS5:", f"[bold green]{w_socks5}[/]")
    stats_table.add_row("Active SOCKS4:", f"[bold yellow]{w_socks4}[/]")
    stats_table.add_row("Active Total:", f"[bold bold green]{w_total}[/]")
    stats_table.add_row("Dead Proxies:", f"[bold red]{dead}[/]")
    
    # Progress rendering
    percentage = int((checked / total * 100)) if total > 0 else 0
    progress_bar = f"Progress: {percentage}% ["
    bar_width = 25
    filled = int(percentage / 100 * bar_width)
    progress_bar += "█" * filled + "░" * (bar_width - filled)
    progress_bar += "]"
    
    # Assemble stats info text block safely
    stats_panel_content = Panel(
        stats_table,
        title="[bold cyan]Stats & Progress[/]",
        style="bold white",
        subtitle=f"[bold green]{progress_bar}[/]"
    )
    layout["stats"].update(stats_panel_content)
    
    # Logs Panel content
    with state_lock:
        log_lines = list(stats["logs"][-12:]) # Last 12 logs
    
    log_text = Text()
    for line in log_lines:
        if "WORKING" in line:
            log_text.append(line + "\n", style="bold green")
        elif "Failed" in line or "Error" in line:
            log_text.append(line + "\n", style="bold red")
        else:
            log_text.append(line + "\n", style="bold white")
            
    layout["logs"].update(Panel(log_text, title="[bold cyan]System Log Output[/]", style="bold white"))
    
    # Footer Panel content (Working proxies list)
    with state_lock:
        latest_working = list(stats["working_list"][-6:]) # Latest 6 working proxies
        
    table = Table(expand=True, padding=(0, 1), box=None)
    table.add_column("IP", style="bold cyan")
    table.add_column("PORT", style="bold white")
    table.add_column("PROTOCOL", style="bold green")
    table.add_column("LATENCY", style="bold yellow")
    table.add_column("COUNTRY", style="bold white")
    table.add_column("ISP", style="dim white")
    
    for p in reversed(latest_working):
        table.add_row(
            p["ip"],
            p["port"],
            p["protocol"].upper(),
            f"{p['latency']} ms",
            p["country"],
            p["isp"][:30]
        )
        
    layout["footer"].update(Panel(table, title="[bold green]Latest Working Proxies Found[/]", style="bold green"))
    
    return layout

def main():
    global stats
    
    console.clear()
    console.print(Panel(Align.center(
        Text.assemble(
            ("\n🛡️  PROXY TOOL TUI TERMINAL ENGINE  🛡️\n", "bold green"),
            ("\nBu araç internet üzerindeki tüm public kaynaklardan proxy toplayıp test eder.\n", "italic white"),
            ("\nAyarları girerek başlatabilirsiniz.\n", "bold cyan")
        )
    ), style="bold blue"))
    
    try:
        concurrency = int(console.input("[bold yellow]Eşzamanlı Çalışacak İş Parçacığı (Threads) [200]: [/]") or 200)
        timeout = float(console.input("[bold yellow]Zaman Aşımı Saniyesi (Timeout) [3]: [/]") or 3.0)
        
        mode = console.input("[bold yellow]Mod Seçin (1: İnternetten Kazı ve Doğrula, 2: Özel proxies.txt Dosyasını Yükle) [1]: [/]") or "1"
    except (ValueError, KeyboardInterrupt):
        console.print("[bold red]\nİşlem iptal edildi.[/]")
        return
        
    custom_proxies = None
    if mode == "2":
        file_path = console.input("[bold yellow]Dosya Yolu Girin [proxies.txt]: [/]") or "proxies.txt"
        if not os.path.exists(file_path):
            console.print(f"[bold red]Hata: '{file_path}' dosyası bulunamadı.[/]")
            return
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()
                custom_proxies = re.split(r'[\n,\s\r]+', content.strip())
                custom_proxies = [p for p in custom_proxies if p]
            add_log(f"Loaded {len(custom_proxies)} custom proxies from {file_path}")
        except Exception as e:
            console.print(f"[bold red]Hata: Dosya okunamadı: {str(e)}[/]")
            return

    # Reset stats
    with state_lock:
        stats["status"] = "scraping" if not custom_proxies else "checking"
        stats["total"] = 0
        stats["checked"] = 0
        stats["working_http"] = 0
        stats["working_socks4"] = 0
        stats["working_socks5"] = 0
        stats["dead"] = 0
        stats["working_list"] = []
        stats["logs"] = []

    stop_event.clear()
    add_log("Engine initialized.")

    # Start checking in background thread
    def worker():
        global stats
        
        if custom_proxies:
            all_proxies = {}
            for item in custom_proxies:
                parts = item.split(':')
                if len(parts) >= 2:
                    ip, port = parts[0], parts[1]
                    proto = "mixed"
                    if len(parts) >= 3:
                        candidate_proto = parts[2].lower()
                        if candidate_proto in ["http", "socks4", "socks5"]:
                            proto = candidate_proto
                    all_proxies[f"{ip}:{port}"] = proto
        else:
            all_proxies = scrape_all_sources_parallel()
            
        valid_candidates = []
        for proxy_key, proto in all_proxies.items():
            try:
                parts = proxy_key.split(':')
                if len(parts) == 2:
                    ip, port = parts[0], parts[1]
                    if ip and port:
                        valid_candidates.append((ip, port, proto))
            except Exception:
                pass
                
        with state_lock:
            stats["total"] = len(valid_candidates)
            stats["status"] = "checking"
            
        if not valid_candidates:
            add_log("No candidates found.")
            with state_lock:
                stats["status"] = "completed"
            return
            
        add_log(f"Verification started: Checking {len(valid_candidates)} proxies...")
        
        checked_count = 0
        start_check_time = time.time()
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as executor:
            futures = {}
            for ip, port, proto in valid_candidates:
                if stop_event.is_set():
                    break
                try:
                    future = executor.submit(check_single_proxy, ip, port, proto, timeout)
                    futures[future] = f"{ip}:{port}"
                except Exception:
                    checked_count += 1
                    
            for future in concurrent.futures.as_completed(futures):
                if stop_event.is_set():
                    for f in futures:
                        f.cancel()
                    break
                    
                try:
                    result = future.result()
                except Exception:
                    result = None
                    
                checked_count += 1
                
                # Speed stats
                elapsed = time.time() - start_check_time
                speed = round(checked_count / elapsed, 1) if elapsed > 0 else 0
                
                with state_lock:
                    stats["checked"] = checked_count
                    stats["speed"] = speed
                    if result:
                        proto = result["protocol"]
                        if proto == "http":
                            stats["working_http"] += 1
                        elif proto == "socks4":
                            stats["working_socks4"] += 1
                        elif proto == "socks5":
                            stats["working_socks5"] += 1
                            
                        stats["working_list"].append(result)
                    else:
                        stats["dead"] += 1
                        
                if result:
                    add_log(f"🟢 [WORKING] {result['ip']}:{result['port']} | {proto.upper()} | {result['latency']}ms | {result['country']}")

        with state_lock:
            if stop_event.is_set():
                stats["status"] = "stopped"
                add_log("Checker stopped by user.")
            else:
                stats["checked"] = stats["total"]
                stats["status"] = "completed"
                add_log("Verification completed successfully!")
                
        save_proxies_to_file()

    thread = threading.Thread(target=worker)
    thread.daemon = True
    thread.start()

    # Enter Live TUI render loop (High FPS for smooth animations)
    with Live(build_tui_layout(), screen=True, refresh_per_second=10) as live:
        try:
            while thread.is_alive():
                live.update(build_tui_layout())
                time.sleep(0.1)
                
            # Final update
            live.update(build_tui_layout())
            time.sleep(1.0)
        except KeyboardInterrupt:
            stop_event.set()
            add_log("Ctrl+C detected, stopping thread...")
            time.sleep(1.0)
            
    console.print("[bold green]\nİşlem tamamlandı! Sonuçlar kaydedildi.[/]")

if __name__ == "__main__":
    main()
