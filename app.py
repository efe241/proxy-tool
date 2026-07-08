import threading
import queue
import time
import json
import re
import socket
import os
import concurrent.futures
import requests
import bs4
from flask import Flask, render_template, jsonify, request, Response, send_file

app = Flask(__name__)

# Global variables to track status
progress = {
    "status": "idle",  # idle, scraping, checking, completed, stopped
    "total_proxies": 0,
    "checked_proxies": 0,
    "working_http": 0,
    "working_socks4": 0,
    "working_socks5": 0,
    "dead_proxies": 0,
    "current_speed": 0,  # checks per second
    "working_list": [],
    "logs": []
}

# Lock for thread-safety (Reentrant Lock to prevent deadlocks)
state_lock = threading.RLock()
# Event to stop checking
stop_event = threading.Event()
# Log queue for SSE
log_queue = queue.Queue()

# High-quality public proxy sources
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
        progress["logs"].append(formatted_msg)
        if len(progress["logs"]) > 1000:
            progress["logs"].pop(0)
    log_queue.put({"type": "log", "message": formatted_msg})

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
            add_log(f"Scraped {count} unique candidate {proto.upper()} proxies from {domain}")
    except Exception as e:
        add_log(f"Failed to scrape from {url[:40]}...: {str(e)}")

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
                                    # Try to extract protocol version from table cells if available
                                    if len(cols) >= 5:
                                        version_text = cols[4].text.strip().lower()
                                        if 'socks4' in version_text:
                                            proto = 'socks4'
                                        elif 'socks5' in version_text:
                                            proto = 'socks5'
                                    all_proxies[proxy_key] = proto
                                    count += 1
            add_log(f"Scraped {count} unique proxies from HTML table on {domain}")
    except Exception as e:
        add_log(f"Failed to scrape HTML from {url[:40]}...: {str(e)}")

def scrape_all_sources_parallel():
    all_proxies = {}
    lock = threading.Lock()
    add_log("Starting parallel proxy list scraping from raw text & HTML table sources...")
    
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    }
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=15) as executor:
        futures = []
        # Raw sources
        for proto, urls in RAW_SOURCES.items():
            for url in urls:
                futures.append(executor.submit(scrape_raw_url, proto, url, all_proxies, lock, headers))
        # HTML table sources
        for proto, urls in HTML_SOURCES.items():
            for url in urls:
                futures.append(executor.submit(scrape_html_url, proto, url, all_proxies, lock, headers))
                
        concurrent.futures.wait(futures)
        
    add_log(f"Scraping completed! Found {len(all_proxies)} unique proxy candidates in total.")
    return all_proxies

def check_single_proxy(ip, port, candidate_type, timeout, test_url):
    if stop_event.is_set():
        return None

    # Determine order of checking protocols
    if candidate_type == "socks":
        protocols_to_test = ["socks5", "socks4"]
    elif candidate_type in ["http", "socks4", "socks5"]:
        protocols_to_test = [candidate_type]
        other_protos = [p for p in ["http", "socks5", "socks4"] if p != candidate_type]
        protocols_to_test.extend(other_protos)
    else:
        protocols_to_test = ["http", "socks5", "socks4"]
    
    # Fast TCP check to filter out dead ports (1.2s timeout)
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(1.2)
        s.connect((ip, int(port)))
        s.close()
    except Exception:
        return None

    verified_proto = None
    latency = 9999
    
    # Test proxy capability using Google 204 (extremely reliable & fast)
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
        return None  # Dead proxy

    # Resolve Country & ISP metadata (Optional, if it fails we still keep the proxy!)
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
        pass  # Fail silently, keeping the verified working status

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
        working_list = list(progress["working_list"])
        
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
        # Save JSON
        with open("proxies.json", "w", encoding="utf-8") as f:
            json.dump(output, f, indent=4, ensure_ascii=False)
            
        # Save plain lists
        for proto in ["http", "socks4", "socks5"]:
            with open(f"{proto}.txt", "w", encoding="utf-8") as f:
                for p in grouped[proto]:
                    f.write(f"{p['ip']}:{p['port']}\n")
                    
        add_log("Successfully saved active proxies to proxies.json, http.txt, socks4.txt, socks5.txt.")
    except Exception as e:
        add_log(f"Error saving proxies: {str(e)}")

def run_proxy_checker(concurrency, timeout, test_url, custom_proxies=None):
    global progress
    
    with state_lock:
        progress["status"] = "scraping" if not custom_proxies else "checking"
        progress["total_proxies"] = 0
        progress["checked_proxies"] = 0
        progress["working_http"] = 0
        progress["working_socks4"] = 0
        progress["working_socks5"] = 0
        progress["dead_proxies"] = 0
        progress["working_list"] = []
        progress["logs"] = []
        
    stop_event.clear()
    
    if custom_proxies:
        all_proxies = {}
        for item in custom_proxies:
            item = item.strip()
            if not item:
                continue
            parts = item.split(':')
            if len(parts) >= 2:
                ip, port = parts[0], parts[1]
                proto = "mixed"
                if len(parts) >= 3:
                    candidate_proto = parts[2].lower()
                    if candidate_proto in ["http", "socks4", "socks5"]:
                        proto = candidate_proto
                all_proxies[f"{ip}:{port}"] = proto
        add_log(f"Loaded {len(all_proxies)} custom proxies from input.")
    else:
        all_proxies = scrape_all_sources_parallel()
        
    if not all_proxies:
        add_log("No proxies found to check.")
        with state_lock:
            progress["status"] = "completed"
        return
        
    with state_lock:
        progress["total_proxies"] = len(all_proxies)
        progress["status"] = "checking"
        
    add_log(f"Verification started: Checking {len(all_proxies)} proxies with {concurrency} workers...")
    
    checked_count = 0
    start_check_time = time.time()
    
    # Filter proxies to make sure we don't try to parse broken strings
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
        progress["total_proxies"] = len(valid_candidates)
        
    if not valid_candidates:
        add_log("No valid proxy candidates parsed.")
        with state_lock:
            progress["status"] = "completed"
        return

    with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as executor:
        futures = {}
        for ip, port, proto in valid_candidates:
            if stop_event.is_set():
                break
            try:
                future = executor.submit(check_single_proxy, ip, port, proto, timeout, test_url)
                futures[future] = f"{ip}:{port}"
            except Exception as e:
                # In case executor is shutting down or full
                checked_count += 1

        for future in concurrent.futures.as_completed(futures):
            if stop_event.is_set():
                # Cancel pending futures to release threads immediately
                for f in futures:
                    f.cancel()
                break
                
            try:
                result = future.result()
            except Exception as e:
                result = None
                
            checked_count += 1
            
            # Speed stats
            elapsed = time.time() - start_check_time
            speed = round(checked_count / elapsed, 1) if elapsed > 0 else 0
            
            with state_lock:
                progress["checked_proxies"] = min(checked_count, progress["total_proxies"])
                progress["current_speed"] = speed
                
                if result:
                    proto = result["protocol"]
                    if proto == "http":
                        progress["working_http"] += 1
                    elif proto == "socks4":
                        progress["working_socks4"] += 1
                    elif proto == "socks5":
                        progress["working_socks5"] += 1
                        
                    progress["working_list"].append(result)
                    log_queue.put({"type": "proxy_found", "proxy": result})
                else:
                    progress["dead_proxies"] += 1

            if result:
                add_log(f"🟢 [WORKING] {result['ip']}:{result['port']} | {proto.upper()} | Latency: {result['latency']}ms | {result['country']}")
                    
    is_stopped = False
    with state_lock:
        if stop_event.is_set():
            progress["status"] = "stopped"
            is_stopped = True
        else:
            progress["checked_proxies"] = progress["total_proxies"]
            progress["status"] = "completed"
            
    if is_stopped:
        add_log("Checker stopped by user.")
    else:
        add_log("Verification completed successfully!")
            
    save_proxies_to_file()

def load_saved_proxies():
    if os.path.exists("proxies.json"):
        try:
            with open("proxies.json", "r", encoding="utf-8") as f:
                data = json.load(f)
            
            working_list = []
            for proto in ["http", "socks4", "socks5"]:
                if proto in data.get("proxies", {}):
                    for item in data["proxies"][proto]:
                        item["protocol"] = proto
                        working_list.append(item)
                        
            summary = data.get("summary", {})
            with state_lock:
                progress["working_list"] = working_list
                progress["working_http"] = summary.get("http", 0)
                progress["working_socks4"] = summary.get("socks4", 0)
                progress["working_socks5"] = summary.get("socks5", 0)
                progress["checked_proxies"] = len(working_list)
                progress["total_proxies"] = len(working_list)
                progress["logs"].append(f"[{time.strftime('%H:%M:%S')}] Loaded {len(working_list)} saved proxies from proxies.json.")
        except Exception as e:
            print(f"Error loading saved proxies: {e}")

# Load previous session results on startup
load_saved_proxies()

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/status")
def get_status():
    with state_lock:
        return jsonify(progress)

@app.route("/start", methods=["POST"])
def start_checking():
    data = request.json or {}
    concurrency = int(data.get("concurrency", 200))
    timeout = float(data.get("timeout", 3.0))
    test_url = data.get("test_url", "http://ip-api.com/json")
    custom_input = data.get("custom_input", "")
    
    with state_lock:
        if progress["status"] in ["scraping", "checking"]:
            return jsonify({"status": "error", "message": "Checker is already running."}), 400
            
    custom_proxies = None
    if custom_input.strip():
        custom_proxies = re.split(r'[\n,\s\r]+', custom_input.strip())
        custom_proxies = [p for p in custom_proxies if p]
        
    t = threading.Thread(target=run_proxy_checker, args=(concurrency, timeout, test_url, custom_proxies))
    t.daemon = True
    t.start()
    
    return jsonify({"status": "success", "message": "Started successfully."})

@app.route("/stop", methods=["POST"])
def stop_checking():
    stop_event.set()
    return jsonify({"status": "success", "message": "Checker stopped."})

@app.route("/reset", methods=["POST"])
def reset_status():
    with state_lock:
        if progress["status"] in ["scraping", "checking"]:
            return jsonify({"status": "error", "message": "Cannot reset while running."}), 400
        progress["status"] = "idle"
        progress["total_proxies"] = 0
        progress["checked_proxies"] = 0
        progress["working_http"] = 0
        progress["working_socks4"] = 0
        progress["working_socks5"] = 0
        progress["dead_proxies"] = 0
        progress["current_speed"] = 0
        progress["working_list"] = []
        progress["logs"] = [f"[{time.strftime('%H:%M:%S')}] System reset. Ready to run."]
    return jsonify({"status": "success", "message": "Reset completed."})

@app.route("/stream")
def sse_stream():
    def event_stream():
        with state_lock:
            initial_data = {
                "type": "init",
                "progress": {
                    "status": progress["status"],
                    "total_proxies": progress["total_proxies"],
                    "checked_proxies": progress["checked_proxies"],
                    "working_http": progress["working_http"],
                    "working_socks4": progress["working_socks4"],
                    "working_socks5": progress["working_socks5"],
                    "dead_proxies": progress["dead_proxies"],
                    "current_speed": progress["current_speed"],
                    "working_list": progress["working_list"],
                    "logs": progress["logs"]
                }
            }
        yield f"data: {json.dumps(initial_data)}\n\n"
        
        while True:
            try:
                event = log_queue.get(timeout=1.0)
                yield f"data: {json.dumps(event)}\n\n"
            except queue.Empty:
                with state_lock:
                    heartbeat_data = {
                        "type": "stats",
                        "status": progress["status"],
                        "total_proxies": progress["total_proxies"],
                        "checked_proxies": progress["checked_proxies"],
                        "working_http": progress["working_http"],
                        "working_socks4": progress["working_socks4"],
                        "working_socks5": progress["working_socks5"],
                        "dead_proxies": progress["dead_proxies"],
                        "current_speed": progress["current_speed"]
                    }
                yield f"data: {json.dumps(heartbeat_data)}\n\n"
                
    return Response(event_stream(), mimetype="text/event-stream")

@app.route("/download/<file_type>")
def download_file(file_type):
    if file_type == "json" and os.path.exists("proxies.json"):
        return send_file("proxies.json", as_attachment=True, download_name="proxies.json")
    elif file_type == "http" and os.path.exists("http.txt"):
        return send_file("http.txt", as_attachment=True, download_name="http.txt")
    elif file_type == "socks4" and os.path.exists("socks4.txt"):
        return send_file("socks4.txt", as_attachment=True, download_name="socks4.txt")
    elif file_type == "socks5" and os.path.exists("socks5.txt"):
        return send_file("socks5.txt", as_attachment=True, download_name="socks5.txt")
    else:
        return jsonify({"status": "error", "message": f"{file_type.upper()} list not found."}), 404

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
