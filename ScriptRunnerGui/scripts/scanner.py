#!/usr/bin/env python3
import os
import sys
import subprocess
import time
import threading

# --- SYSTEM MODULE CHECK ---
try:
    from scapy.all import sniff, Dot11, IP, ICMP, TCP, UDP, DNS, DNSQR, send, Raw, ARP, Ether, srp, wrpcap
    import networkx as nx
    import matplotlib.pyplot as plt
except ImportError:
    print("[-] MISSING DEFENSIVE/GRAPHICS MODULES!")
    print("    Please run the following command in your Debian terminal to install them:")
    print("\n    sudo apt update && sudo apt install python3-scapy python3-networkx python3-matplotlib python3-numpy -y\n")
    sys.exit(1)

# --- GLOBAL DATABASES AND VARIABLES ---
COMMON_OUIS = {
    "00:05:78": "Apple", "00:0D:93": "Apple", "00:10:FA": "Apple", "00:1E:C2": "Apple",
    "00:00:F0": "Samsung", "00:07:AB": "Samsung", "00:12:47": "Samsung",
    "00:1A:11": "Google", "3C:5A:B4": "Google", "48:D6:D5": "Google",
    "00:03:FF": "Microsoft", "00:0D:3A": "Microsoft",
    "00:03:47": "Intel", "00:0C:F1": "Intel", "00:13:02": "Intel"
}

INTERFACE = ""
SUBNET = ""
ROUTER_IP = ""
captured_packets = []
ids_running = False

def clear_screen():
    os.system('clear')

def check_root():
    if os.geteuid() != 0:
        print("[-] THIS PROGRAM MUST BE RUN WITH SUDO (AS ROOT)!")
        print("    Launch: sudo python3 fort.py")
        sys.exit(1)

def initialize_setup():
    """Startup configuration: Prompt for Interface and Subnet"""
    global INTERFACE, SUBNET, ROUTER_IP
    check_root()
    clear_screen()
    print("=======================================================")
    print("             FORT FORTRESS - STARTUP SETTINGS          ")
    print("=======================================================")
    
    print("[*] Available network interfaces on your machine:")
    os.system("ip -br link show | awk '{print \"  -> \" $1}'")
    print("-------------------------------------------------------")
    
    while True:
        iface_input = input("Enter the interface to use (e.g., eth0, wlan0): ").strip()
        if iface_input:
            INTERFACE = iface_input
            break
        print("[-] Interface name cannot be empty!")

    while True:
        subnet_input = input("Enter the local subnet (default: 192.168.1.0/24): ").strip()
        if not subnet_input:
            SUBNET = "192.168.1.0/24"
            break
        else:
            SUBNET = subnet_input
            break
            
    try:
        base_ip = SUBNET.split('/')
        ip_parts = base_ip[0].split('.')
        ROUTER_IP = f"{ip_parts[0]}.{ip_parts[1]}.{ip_parts[2]}.1"
    except Exception:
        ROUTER_IP = "192.168.1.1"

def is_randomized_mac(mac):
    if len(mac) < 2: return False
    return mac[1].upper() in ['2', '6', 'A', 'E']

def identify_device(mac):
    mac = mac.lower()
    if is_randomized_mac(mac): return "Protected (Random)"
    oui = mac[:8].upper()
    if oui in COMMON_OUIS: return COMMON_OUIS[oui]
    return "Unknown"

def passive_os_fingerprint(packet):
    """Passive OS fingerprinting based on TTL values"""
    if packet.haslayer(IP):
        ttl = packet[IP].ttl
        if ttl <= 64:
            return "Linux/Android/iOS"
        elif ttl <= 128:
            return "Windows OS"
        else:
            return "Network Device/Cisco"
    return "Unknown OS"

def monitor_on():
    print(f"\n[*] Switching {INTERFACE} to MONITOR mode...")
    try:
        subprocess.run(["systemctl", "stop", "NetworkManager"], check=True)
        subprocess.run(["ip", "link", "set", INTERFACE, "down"], check=True)
        subprocess.run(["iw", "dev", INTERFACE, "set", "type", "monitor"], check=True)
        subprocess.run(["ip", "link", "set", INTERFACE, "up"], check=True)
        print("[+] SUCCESS! MONITOR mode is active.")
    except Exception as e: 
        print(f"[-] Error: {e}. Are you sure your network card supports monitor mode?")
    input("\nPress Enter...")

def monitor_off():
    print(f"\n[*] Restoring {INTERFACE} to MANAGED mode...")
    try:
        subprocess.run(["ip", "link", "set", INTERFACE, "down"], check=True)
        subprocess.run(["iw", "dev", INTERFACE, "set", "type", "managed"], check=True)
        subprocess.run(["ip", "link", "set", INTERFACE, "up"], check=True)
        subprocess.run(["systemctl", "start", "NetworkManager"], check=True)
        print("[+] SUCCESS! Back in managed network mode.")
    except Exception as e: 
        print(f"[-] Error: {e}")
    input("\nPress Enter...")

def packet_callback(packet):
    global captured_packets
    captured_packets.append(packet)
    
    if packet.haslayer(Dot11):
        if packet.type == 0 and packet.subtype == 8:
            try: ssid = packet.info.decode('utf-8', errors='ignore')
            except: ssid = "Unknown"
            ssid = ssid if ssid else "<HIDDEN WI-FI>"
            print(f"[ROUTER] MAC: {packet.addr2} | Vendor: {identify_device(packet.addr2)} | SSID: {ssid}")
        elif packet.type == 0 and packet.subtype == 4:
            try: ssid = packet.info.decode('utf-8', errors='ignore')
            except: ssid = "Unknown"
            print(f"[PROBING CLIENT] MAC: {packet.addr2} -> Probed network: {ssid}")
            
    elif packet.haslayer(IP):
        src_ip = packet[IP].src
        dst_ip = packet[IP].dst
        os_guess = passive_os_fingerprint(packet)
        
        if packet.haslayer(TCP):
            print(f"[TCP] {src_ip} -> {dst_ip} | Estimated OS: {os_guess} | Port: {packet[TCP].dport}")
        elif packet.haslayer(UDP):
            print(f"[UDP] {src_ip} -> {dst_ip} | Estimated OS: {os_guess} | Port: {packet[UDP].dport}")

def start_sniffing():
    global captured_packets
    captured_packets = []
    print(f"\n[*] Starting sniffing on {INTERFACE}... (Press CTRL+C to stop)")
    print("[*] Captured packets will be automatically saved to fort_dump.pcap.\n" + "-"*60)
    try: 
        sniff(iface=INTERFACE, prn=packet_callback, store=0)
    except KeyboardInterrupt: 
        print("\n[-] Sniffing stopped.")
        if captured_packets:
            wrpcap("fort_dump.pcap", captured_packets)
            print(f"[+] {len(captured_packets)} packets successfully saved to fort_dump.pcap!")
    except Exception as e: 
        print(f"[-] Error: {e}.")
    input("\nPress Enter...")

def get_mac_address(ip):
    try:
        ans, _ = srp(Ether(dst="ff:ff:ff:ff:ff:ff")/ARP(pdst=ip), timeout=2, iface=INTERFACE, verbose=False)
        for _, rcv in ans:
            return rcv.hwsrc
    except:
        return None
    return None

def arp_ids_callback(packet):
    if packet.haslayer(ARP) and packet[ARP].op == 2:
        sender_ip = packet[ARP].psrc
        sender_mac = packet[ARP].hwsrc
        
        if sender_ip == ROUTER_IP:
            real_mac = get_mac_address(ROUTER_IP)
            if real_mac and sender_mac.lower() != real_mac.lower():
                print(f"\n[!!! ALERT !!!] ARP SPOOFING ATTACK DETECTED!")
                print(f"    Someone is spoofing the Router ({ROUTER_IP})!")
                print(f"    Attacker MAC address: {sender_mac} | Real Router MAC: {real_mac}")
                print("[*] Activating active defense: Adding static ARP table entry...")
                
                subprocess.run(["ip", "neigh", "replace", ROUTER_IP, "lladdr", real_mac, "dev", INTERFACE], check=False)
                print("[+] DEFENSE ACTIVE: Router MAC address locked, attack blocked.")

def start_arp_ids():
    global ids_running
    if ids_running:
        print("\n[-] The IDS system is already running in the background!")
        input("\nPress Enter...")
        return
        
    print(f"\n[*] Starting FORT IDS... Monitoring gateway {ROUTER_IP} on {INTERFACE}...")
    print("[+] Defense system is active. If an attack is detected, an alert will appear above the main menu.")
    
    ids_running = True
    t = threading.Thread(target=lambda: sniff(iface=INTERFACE, filter="arp", prn=arp_ids_callback, store=0), daemon=True)
    t.start()
    input("\nPress Enter to return to the menu (IDS will keep running)...")

def generate_network_map():
    print(f"\n[*] Generating network map in the {SUBNET} range...")
    print("[!] Note: Your network card must be in NORMAL (Managed) mode for this!")
    
    try:
        ans, unans = srp(Ether(dst="ff:ff:ff:ff:ff:ff")/ARP(pdst=SUBNET), timeout=3, iface=INTERFACE, verbose=False)
    except Exception as e:
        print(f"[-] An error occurred: {e}")
        input("\nPress Enter...")
        return

    if not ans:
        print("[-] No live devices found. Check your connection!")
        input("\nPress Enter...")
        return

    G = nx.Graph()
    router_label = f"ROUTER\n({ROUTER_IP})"
    G.add_node(router_label, type='router')

    print(f"[+] Devices found: {len(ans)}. Building map...")

    for snd, rcv in ans:
        ip = rcv.psrc
        mac = rcv.hwsrc
        if ip == ROUTER_IP: continue
            
        os_tip = identify_device(mac)
        node_label = f"{os_tip}\n({ip})\n{mac}"
        G.add_node(node_label, type='device')
        G.add_edge(router_label, node_label)

    plt.figure(figsize=(10, 8))
    plt.title("FORT FORTRESS - INTELLIGENT NETWORK MAP", fontsize=14, fontweight='bold')
    pos = nx.spring_layout(G, k=0.5, iterations=50)
    
    node_colors = []
    for node, data in G.nodes(data=True):
        if data.get('type') == 'router': node_colors.append('#FF4136')
        else: node_colors.append('#0074D9')

    nx.draw_networkx_nodes(G, pos, node_color=node_colors, node_size=2500, alpha=0.9)
    nx.draw_networkx_edges(G, pos, width=2, edge_color='#AAAAAA')
    nx.draw_networkx_labels(G, pos, font_size=8, font_weight='bold', font_color='black')

    print("[+] Network map window opened! (Close the window to continue)")
    plt.axis('off')
    plt.tight_layout()
    plt.show()

def craft_packets_menu():
    while True:
        clear_screen()
        print("=======================================================")
        print("           SCAPY UNIVERSAL PACKET CRAFTER              ")
        print("=======================================================")
        print(" [1] ICMP (Ping) - With spoofed source IP")
        print(" [2] TCP SYN - For port scanning / testing")
        print(" [3] UDP Data transmission to custom port")
        print(" [4] Spoofed DNS Query")
        print(" [5] Back to main menu")
        print("=======================================================")
        choice = input("Choose (1-5): ").strip()
        if choice == "5": 
            break
        target_ip = input("Target device IP address: ").strip()
        if not target_ip: 
            continue
        try:
            if choice == "1":
                src_ip = input("Spoofed source IP address: ").strip()
                packet = IP(src=src_ip, dst=target_ip) / ICMP()
                send(packet, verbose=False)
                print("[+] ICMP packet sent!")
            elif choice == "2":
                port = int(input("Target port number: "))
                packet = IP(dst=target_ip) / TCP(sport=12345, dport=port, flags="S")
                send(packet, verbose=False)
                print(f"[+] TCP SYN packet sent!")
            elif choice == "3":
                port = int(input("Target port number: "))
                msg = input("Message to send: ")
                packet = IP(dst=target_ip) / UDP(sport=5555, dport=port) / Raw(load=msg.encode())
                send(packet, verbose=False)
                print(f"[+] UDP packet sent!")
            elif choice == "4":
                domain = input("Domain to query (e.g., google.com): ").strip()
                packet = IP(dst=target_ip)/UDP(dport=53)/DNS(rd=1, qd=DNSQR(qname=domain))
                send(packet, verbose=False)
                print(f"[+] DNS query sent!")
        except Exception as e:
            print(f"[-] Error: {e}")
        input("\nPress Enter...")

def main_menu():
    while True:
        clear_screen()
        print("=======================================================")
        print("        FORT FORTRESS - UNIVERSAL DEFENSIVE TOOL       ")
        print("=======================================================")
        print(f" Interface: [ {INTERFACE} ] | Target: [ {SUBNET} ] | Router: [ {ROUTER_IP} ]")
        print(f" IDS Status: [ {'ACTIVE' if ids_running else 'DISABLED'} ]")
        print("-------------------------------------------------------")
        print(" [1] Enable Monitor Mode  (Internet OFF)")
        print(" [2] Disable Monitor Mode (Internet ON)")
        print(" [3] Sniffing + OS Fingerprinting & PCAP Save")
        print(" [4] Custom Packet Crafter Submenu")
        print(" [5] INTELLIGENT NETWORK MAP")
        print(" [6] REAL-TIME ARP ATTACK DETECTOR & DEFENSE (IDS)")
        print(" [7] Exit")
        print("=======================================================")
        choice = input("Choose (1-7): ").strip()
        if choice == "1": monitor_on()
        elif choice == "2": monitor_off()
        elif choice == "3": start_sniffing()
        elif choice == "4": craft_packets_menu()
        elif choice == "5": generate_network_map()
        elif choice == "6": start_arp_ids()
        elif choice == "7": sys.exit(0)

if __name__ == '__main__':
    initialize_setup()
    main_menu()
