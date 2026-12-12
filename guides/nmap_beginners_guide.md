# 🔍 Nmap Beginner's Guide

> **⚠️ Ethical & Legal Disclaimer:** Only run Nmap scans on networks, IP ranges, and devices you own or have explicit written permission to test (such as a home lab or virtual machine environment). Scanning unauthorized targets can be illegal, disruptive, or flagged as hostile activity.

## 1. Installing & Basic Usage

Before running your first scan, check if Nmap is installed on your Debian system:

```bash
nmap --version
```

If it is not installed yet, install it via `apt`:

```bash
sudo apt update && sudo apt install nmap -y
```

### Basic Scan Syntax

```bash
nmap [scan_type] [options] [target]
```

* `[target]` can be a single IP (`192.168.1.10`), a hostname (`scanme.nmap.org` only when permitted), an IP range (`192.168.1.1-50`), or a subnet (`192.168.1.0/24`).
* Many scan types (such as SYN scan or OS detection) require `sudo` because they send raw network packets.

## 2. Host Discovery (Finding Active Devices)

Before scanning ports in detail, find out which hosts are online on your local network without doing a full port scan first:

```bash
nmap -sn 192.168.1.0/24        # Ping / ARP host discovery (no port scan)
```

> **💡 Tip:** On a local Ethernet or Wi-Fi network, Nmap uses ARP requests for host discovery, which is fast and reliable even if a device blocks standard ICMP pings.

## 3. Port Scanning Basics

By default, Nmap scans the **1,000 most common TCP ports**. You can customize which ports are checked:

```bash
nmap 192.168.1.15               # Default TCP scan on top 1,000 ports
nmap -p 80,443 192.168.1.15     # Scan specific ports only
nmap -p 1-1024 192.168.1.15     # Scan a port range
nmap -p- 192.168.1.15           # Scan all 65,535 TCP ports (slower)
```

### Common Scan Techniques

```bash
sudo nmap -sS 192.168.1.15      # TCP SYN ("stealth") scan — fast and standard for root/sudo
nmap -sT 192.168.1.15           # TCP Connect scan — full handshake, works without root
sudo nmap -sU -p 53,67,123,161 192.168.1.15  # UDP scan on common services (slower)
```

### Port States You Will See

* `open` — An application is actively accepting connections or packets on this port.
* `closed` — The port is reachable, but no service is listening on it.
* `filtered` — A firewall, filter, or network obstacle is blocking Nmap from telling whether the port is open or closed.

## 4. Service Versions, OS Detection & Safe Scripts

Once you find open ports, you can gather more context about what is running behind them:

```bash
sudo nmap -sV 192.168.1.15      # Detect service names and version numbers
sudo nmap -O 192.168.1.15       # Best-effort operating system (OS) fingerprinting
sudo nmap -sC 192.168.1.15      # Run Nmap's default safe NSE (Scripting Engine) checks
sudo nmap -sV -sC 192.168.1.15  # Common combination for service info + safe scripts
```

> **💡 Tip:** Avoid `-A` (Aggressive scan) on unfamiliar or fragile lab devices at first—it combines OS detection, version detection, script scanning, and traceroute, which is noisier and slower.

## 5. Timing & Saving Scan Results

Control scan speed and export your findings so you can review or share them later:

```bash
nmap -T3 192.168.1.15           # Normal timing (default: T0 paranoid to T5 insane)
nmap -T4 -F 192.168.1.15        # Faster timing (-T4) on fast (-F) top 100 ports
nmap -oN scan_result.txt 192.168.1.15   # Save human-readable output to a .txt file
nmap -oA lab_scan 192.168.1.15          # Save in normal (.nmap), grepable (.gnmap), and XML (.xml)
```

## 6. Quick Reference Workflow

A practical step-by-step order for a beginner in a lab:

```bash
nmap -sn 192.168.1.0/24                 # 1. Discover live hosts on the subnet
sudo nmap -sS 192.168.1.15              # 2. Check open TCP ports on a target host
sudo nmap -sV -sC -p 22,80,443 192.168.1.15 -oN target_report.txt  # 3. Inspect services & save report
```

## 📋 Quick Command Summary

| Phase | Key Commands | Purpose |
| :--- | :--- | :--- |
| **1. Host Discovery** | `nmap -sn [subnet]` | Find active devices on the network without port scanning. |
| **2. Port Selection** | `-p 80,443`, `-p 1-1024`, `-p-`, `-F` | Target specific ports, ranges, all 65,535 ports, or fast top 100. |
| **3. Scan Types** | `sudo nmap -sS`, `nmap -sT`, `sudo nmap -sU` | Run SYN scans, TCP connect scans, or UDP service checks. |
| **4. Intel & NSE** | `-sV`, `-O`, `-sC` | Identify service versions, guess OS, and run default safe scripts. |
| **5. Output & Speed** | `-T3` / `-T4`, `-oN file.txt`, `-oA prefix` | Adjust scan timing and save results to readable or structured files. |