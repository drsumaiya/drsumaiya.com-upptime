# 🔍 Clarity UX & Upptime Correlation Report — DrSumaiya.com
*Date: `2026-12-21` • Audited: `2026-12-21 08:21:49 UTC` • Profile: `core` • Status: **🔴 Critical** • Baseline: `22d` (`robust_z_score`)*

## 📊 Daily Real-User & Bot Summary
| Metric | Value | Baseline Median | Robust Z-Score |
| :--- | :---: | :---: | :---: |
| **Human Sessions** | 252 | — | `—` |
| **Distinct Users (Project)** | 253 | 162.0 | `2.79` |
| **Bot Sessions** | 65 | — | `—` |
| **Bot Share (`bots / all`)** | 20.5% | 43.3% | `-2.34` |
| **Script Errors (`%`)** | 5 (1.98%) | 0.0 | `1.34` |
| **Dead Clicks (`%`)** | 6 (1.98%) | 3.535 | `-0.52` |
| **Rage Clicks (`%`)** | 0 (0.00%) | 0.0 | `0.0` |
| **Quickbacks (`%`)** | 0 (0.00%) | 0.0 | `0.0` |
| **Avg Scroll Depth** | 22.7% | 18.5 | `0.95` |
| **Avg Active Time** | 18.9s | 25.475 | `-0.78` |

## 🔗 Cross-Source Correlation Findings
### 🔴 HIGH: Silent Frontend / UX Breakage (HTTP 200 OK) (`silent-frontend-breakage`)
- **Likely Root Cause:** Broken WordPress plugin JS, theme asset conflict, or client-side form/button handler failure invisible to HTTP 200 probes.
- Signal: Upptime endpoints operational (6 checked)
- Signal: Synthetic forms status: PASS
- Signal: Clarity UX anomalies: URL-level funnel faults

### 🔴 HIGH: Endpoint Instability / Status Flapping (`upptime-flapping`)
- **Likely Root Cause:** Intermittent origin 5xx errors, TLS/WAF drops, or upstream hosting instability.
- Signal: Affected endpoints: DrSumaiya.com, DrSumaiya - Inquiry Form, DrSumaiya - Booking Form, DrSumaiya - Success Stories Post, DrSumaiya - DB & REST API, DrSumaiya - Form Assets (CSS)

## 📱 Device Isolation (Mobile vs PC vs Tablet)
| Device | Human Sessions | Bot Sessions | Dead Click % | Rage Click % | Script Errors | Scroll Depth | Active Time |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Mobile** | 68 | 31 | 2.94% | 0.00% | 0 | 15.8% | 29s |
| **PC** | 183 | 32 | 1.64% | 0.00% | 5 | 25.4% | 15s |
| **Tablet** | 2 | 0 | 0.00% | 0.00% | 0 | 7.0% | 3s |
| **Other** | 0 | 3 | 0.00% | 0.00% | 0 | 0.0% | 0s |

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
| `https://drsumaiya.com/` | **21** | 34 | 38.2% |
| `https://drsumaiya.com/inquiry-form/` | **7** | 8 | 46.7% |
| `https://drsumaiya.com/post/transforming-health-and-lives-real-success-stories-from-dr-sumaiyas-nutricare-clinic/` | **6** | 6 | 50.0% |
| `https://drsumaiya.com/post/category/lifestyle-medicine/` | **4** | 0 | 100.0% |
| `https://drsumaiya.com/post/the-ultimate-guide-to-mass-gainers-benefits-risks-and-how-to-choose-the-right-one/` | **3** | 2 | 60.0% |
| `https://drsumaiya.com/post/hypothyroidism-bloating-and-gut-health/` | **2** | 0 | 100.0% |
| `https://drsumaiya.com/post/almond-flour-vs-coconut-flour-for-diabetes-and-pcos/` | **2** | 0 | 100.0% |
| `https://drsumaiya.com/post/7-types-of-stool-and-what-each-one-says-about-your-gut/` | **2** | 2 | 50.0% |
