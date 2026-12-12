# 🛡️ Debian Cybersec Toolkit

> **⚠️ Legal Disclaimer:** These scripts and tutorials are for educational purposes and authorized security testing only. The author is not responsible for any misuse. Only test on networks you own or have explicit permission to test.

## 📖 Table of Contents
- [Prerequisites](#prerequisites)
- [Guides](#guides)
- [Scripts](#scripts)
- [Contributing](#contributing)

## 💻 Prerequisites
- **OS:** Debian 12 (Bookworm) or compatible (Kali/Parrot)
- **Python:** 3.10+
- **Dependencies:** Run `pip install -r requirements.txt` before using Python scripts.

## 📚 Guides
- [Bettercap Beginner's Guide](guides/bettercap_beginners_guide.md) - *Learn network reconnaissance and MiTM attacks.*
- *(Coming Soon: Nmap Automation Guide)*

## 🛠️ Scripts
- **Python:** Located in `scripts/python/`
- **Bash:** Located in `scripts/bash/`

## 🤝 Contributing
This repo is shared with my study group. If you find a bug or want to add a script, please open an Issue or submit a Pull Request!



## 🛠️ Featured Tools

### 🛡️ FORT FORTRESS (`scripts/scanner.py`)
A universal defensive and monitoring suite.
* **Features:** Real-time ARP Spoofing IDS with active defense, Passive OS Fingerprinting, Wi-Fi Sniffing, and Visual Network Mapping.
* **Usage:** `sudo python3 scripts/scanner.py`

### 🌐 Web Audit Tool (`scripts/web_audit.py`)
Passive web server security assessment.
* **Features:** TLS/SSL inspection, Security Header analysis (HSTS, CSP), Sensitive path discovery (`.env`, `.git`), and automated `.txt` reporting.
* **Usage:** `python3 scripts/web_audit.py [target_url]`
