# 🔍 Clarity UX & Upptime Correlation Report — DrSumaiya.com
*Date: `2026-12-21` • Audited: `2026-12-21 21:53:33 UTC` • Profile: `full` • Status: **🔴 Critical** • Baseline: `22d` (`robust_z_score`)*

## 📊 Daily Real-User & Bot Summary
| Metric | Value | Baseline Median | Robust Z-Score |
| :--- | :---: | :---: | :---: |
| **Human Sessions** | 444 | — | `—` |
| **Distinct Users (Project)** | 448 | 162.0 | `8.77` |
| **Bot Sessions** | 67 | — | `—` |
| **Bot Share (`bots / all`)** | 13.1% | 43.3% | `-3.1` |
| **Script Errors (`%`)** | 28 (6.31%) | 0.0 | `4.26` |
| **Dead Clicks (`%`)** | 36 (2.70%) | 3.535 | `-0.28` |
| **Rage Clicks (`%`)** | 0 (0.00%) | 0.0 | `0.0` |
| **Quickbacks (`%`)** | 0 (0.00%) | 0.0 | `0.0` |
| **Avg Scroll Depth** | 24.2% | 18.5 | `1.29` |
| **Avg Active Time** | 15.4s | 25.475 | `-1.19` |

## 🔗 Cross-Source Correlation Findings
### 🔴 HIGH: Silent Frontend / UX Breakage (HTTP 200 OK) (`silent-frontend-breakage`)
- **Likely Root Cause:** Broken WordPress plugin JS, theme asset conflict, or client-side form/button handler failure invisible to HTTP 200 probes.
- Signal: Upptime endpoints operational (6 checked)
- Signal: Synthetic forms status: PASS
- Signal: Clarity UX anomalies: script_error_pct

### 🔴 HIGH: Browser / OS Specific UX Friction (`browser-os-ux-regression`)
- **Likely Root Cause:** Browser-specific JS compatibility issue (e.g., iOS Safari WebKit, in-app WebView, or Edge CSS/script handling).
- Signal: Chrome / ChromeOS (264 sessions): script_errors 10.23%

### 🔴 HIGH: Endpoint Instability / Status Flapping (`upptime-flapping`)
- **Likely Root Cause:** Intermittent origin 5xx errors, TLS/WAF drops, or upstream hosting instability.
- Signal: Affected endpoints: DrSumaiya.com, DrSumaiya - Inquiry Form, DrSumaiya - Booking Form, DrSumaiya - Success Stories Post, DrSumaiya - DB & REST API, DrSumaiya - Form Assets (CSS)

## 📱 Device Isolation (Mobile vs PC vs Tablet)
| Device | Human Sessions | Bot Sessions | Dead Click % | Rage Click % | Script Errors | Scroll Depth | Active Time |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Mobile** | 48 | 30 | 4.17% | 0.00% | 0 | 21.0% | 53s |
| **PC** | 398 | 40 | 2.51% | 0.00% | 28 | 25.1% | 11s |
| **Tablet** | 2 | 0 | 0.00% | 0.00% | 0 | 7.0% | 3s |
| **Other** | 0 | 6 | 0.00% | 0.00% | 0 | 0.0% | 0s |

## 🌐 Top Browser × OS Pairings
| Browser / OS | Human Sessions | Bot Sessions | Dead Click % | Script Errors | Scroll Depth |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Chrome / ChromeOS** | 264 | 3 | 3.03% | 27 | 29.2% |
| **Chrome / Windows** | 66 | 8 | 1.52% | 1 | 16.1% |
| **Chrome / MacOSX** | 29 | 9 | 0.00% | 0 | 7.2% |
| **ChromeMobile / Android** | 22 | 15 | 4.55% | 0 | 26.6% |
| **MobileSafari / IOS** | 18 | 14 | 5.56% | 0 | 20.8% |
| **Chrome / Linux** | 18 | 14 | 0.00% | 0 | 28.9% |
| **Edge / Windows** | 17 | 0 | 5.88% | 0 | 23.5% |
| **ChromeMobile / IOS** | 8 | 0 | 0.00% | 0 | 6.0% |
| **Firefox / Windows** | 4 | 6 | 0.00% | 0 | 25.0% |
| **SamsungInternet / Android** | 2 | 0 | 0.00% | 0 | 4.0% |

## 🌍 Top Countries (Human vs Bot Traffic)
| Country | Human Sessions | Bot Sessions | Bot Share | Quickback % | Scroll Depth |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **India** | 194 | 2 | 1.0% | 0.00% | 26.0% |
| **United States** | 186 | 26 | 12.3% | 0.00% | 25.6% |
| **Ghana** | 7 | 0 | 0.0% | 0.00% | 7.0% |
| **Netherlands** | 6 | 8 | 57.1% | 0.00% | 39.3% |
| **Poland** | 6 | 6 | 50.0% | 0.00% | 7.8% |
| **Malaysia** | 6 | 0 | 0.0% | 0.00% | 23.7% |
| **France** | 6 | 0 | 0.0% | 0.00% | 5.7% |
| **Germany** | 5 | 1 | 16.7% | 0.00% | 7.4% |
| **United Kingdom** | 4 | 0 | 0.0% | 0.00% | 11.2% |
| **Philippines** | 4 | 0 | 0.0% | 0.00% | 5.8% |

## 📣 Acquisition Channels & Sources
| Channel / Source | Human Sessions | Bot Sessions | Dead Click % | Quickback % | Scroll Depth |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Other / (none)** | 299 | 69 | 2.34% | 0.00% | 24.1% |
| **OrganicSearch / google** | 71 | 1 | 5.63% | 0.00% | 32.0% |
| **Direct / drsumaiya.com** | 46 | 2 | 0.00% | 0.00% | 16.3% |
| **OrganicSearch / bing** | 17 | 0 | 0.00% | 0.00% | 23.8% |
| **Referral / duckduckgo.com** | 4 | 0 | 0.00% | 0.00% | 11.5% |
| **OrganicSearch / yahoo** | 4 | 0 | 25.00% | 0.00% | 26.2% |
| **Direct / www.crecomy.com** | 3 | 5 | 0.00% | 0.00% | 41.3% |
| **Referral / www.drsumaiya.com** | 2 | 0 | 0.00% | 0.00% | 32.5% |
| **Referral / l.wl.co** | 2 | 0 | 0.00% | 0.00% | 19.5% |

## ⚡ Upptime Infrastructure Context (24h vs 7d)
| Endpoint | Status | 24h Avg | 7d Avg | 24h p95 | Latency Spike |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **DrSumaiya.com** | `up` | 77 ms | 169 ms | 77 ms | ✅ No |
| **DrSumaiya - Inquiry Form** | `up` | 251 ms | 184 ms | 251 ms | ✅ No |
| **DrSumaiya - Booking Form** | `up` | 13 ms | 150 ms | 13 ms | ✅ No |
| **DrSumaiya - Success Stories Post** | `up` | 17 ms | 292 ms | 17 ms | ✅ No |
| **DrSumaiya - DB & REST API** | `up` | 251 ms | 309 ms | 251 ms | ✅ No |
| **DrSumaiya - Form Assets (CSS)** | `up` | 11 ms | 122 ms | 11 ms | ✅ No |

## 🤖 Top Bot Traffic Hotspots (24h)
| URL | Bot Sessions | Human Sessions | Bot Share |
| :--- | :---: | :---: | :---: |
| `https://drsumaiya.com/` | **15** | 42 | 26.3% |
| `https://drsumaiya.com/inquiry-form/` | **7** | 8 | 46.7% |
| `https://drsumaiya.com/post/transforming-health-and-lives-real-success-stories-from-dr-sumaiyas-nutricare-clinic/` | **6** | 4 | 60.0% |
| `https://drsumaiya.com/post/choosing-the-right-wheat-for-blood-sugar-management-a-dietitians-perspective/` | **3** | 2 | 60.0% |
| `https://drsumaiya.com/post/choosing-the-right-salt-a-registered-dietitians-complete-guide/` | **3** | 2 | 60.0% |
| `https://drsumaiya.com/post/the-future-of-food-innovations-shaping-what-we-eat/` | **2** | 0 | 100.0% |
| `https://drsumaiya.com/post/tag/consultation/` | **2** | 0 | 100.0% |
| `https://drsumaiya.com/post/tag/cognitive-health/` | **2** | 0 | 100.0% |
