# Channel Performance Audit (2026-12-13)

Here is your **Weekly Channel Audit Report** based strictly on the provided live JSON analytics data.

---

# 📊 Weekly Channel Audit Report
**Audit Date:** 13 December 2026  
**Brand / Handle:** Overthinking Seeker (`overthinking_seeker`)

---

## 1. Executive Scorecard Table

| Metric | YouTube (`Overthinking Seeker`) | Facebook (`Overthinking Seeker`) | Instagram (`overthinking_seeker`) |
| :--- | :--- | :--- | :--- |
| **Total Audience / Followers** | 65 Subscribers | 14,279 Followers | 20 Followers |
| **Total Content Count** | 40 Videos | N/A (API fetch issue) | 45 Reels/Posts |
| **28-Day Total Views / Reach** | 2,718 Views | 67 Page Views | 1,026 – 1,280 Reach per Reel |
| **28-Day Engagements** | 16 Likes (0 Comments, 0 Shares) | 210 Post Engagements | 222 Interactions across recent 12 Reels |
| **Net Subscriber / Follower Growth (28d)**| +14 Subscribers | +14,280 Page Follows | N/A (Current Total: 20) |
| **Avg View Percentage / Duration** | 3.15% AVP (28 sec AVD) | N/A | N/A |

---

## 2. Kya Chal Raha Hai (Top Winners)

Data ke mutabiq, content angle jo **Daily Life Glitches, Health Warnings, aur Curiosity Questions** par focused hai, wo sabse achha perform kar raha hai.

### 🏆 Top Performing Content (Instagram & YouTube)

1. **"Raat Ko 3 Baje Achanak Neend Kyun Khulti Hai? 😱⏰" (Instagram Reel)**
   * **Metrics:** 31 Total Interactions | 22 Likes | 4 Saves | 5 Shares | 1,168 Reach
   * **Why it worked:** Strong psychological hook ("3 AM Cortisol Glitch"). High saves aur shares indicate ki audience is content ko informative aur personal relatable maanti hai.

2. **"ATM ya mall ka bill haath mein pakad kar ghumte ho? BPA Khatra" (Instagram Reel)**
   * **Metrics:** 22 Total Interactions | 16 Likes | 2 Saves | 4 Shares | 1,262 Reach
   * **Why it worked:** Daily habit warning ("Fear + Safety secret"). People share health warning videos with family & friends.

3. **"Gym vs Diet: Which Burns More Fat?" (Instagram Reel)**
   * **Metrics:** 20 Total Interactions | 6 Likes | 2 Saves | **10 Shares** | 1,168 Reach
   * **Why it worked:** Highest shares across all Reels! Debate/Vs format driving maximum external sharing.

4. **"Why Do Some Planes Have Blue Seats? ✈️" (Instagram Reel)**
   * **Metrics:** 23 Total Interactions | 22 Likes | 1,280 Reach (Highest overall Reach)
   * **Why it worked:** Mind-boggling visual curiosity angle.

5. **YouTube Top Retention Videos (28d Analytics)**
   * **Video ID `xSrEEwQTsas`:** 80.74% AVP | 231 sec AVD (Longer format engagement is strong).
   * **Video ID `dbht36nWY_4`:** 73.42% AVP | 51 sec AVD (Short-form standard retention).

---

## 3. Red Flags & Bottlenecks

### ⚠️ Platform 1: YouTube Algorithm Freeze & Extremely Low Retention
* **Over-posting vs 0 Views Issue:** 11-13 December ke beech daily 4-6 Shorts post hue hain (`ZHT0Yn5nyNs`, `NkLVeleHWe0`, `rXPO9q8CuEc`, etc.), lekin zyada tar recent videos par **0 se 1 views** hain. Platform par over-posting ki wajah se algorithm distribution limit ho raha hai.
* **Low Average View Percentage (3.15% AVP):** 28-day overview mein overall average view percentage sirf 3.15% hai, jo Short-form videos ke liye bohot kam hai (ideal > 70%).
* **Zero Community Interaction:** 28 days mein YouTube par **0 Shares** aur **0 Comments** hue hain. Content viewer action provoke nahi kar raha.

### ⚠️ Platform 2: Instagram High Reach vs Low Follower Conversion
* Every Reel is consistently fetching **1,000–1,280 Reach**, but total follower count is stuck at **20**.
* **Reason:** Reels viral ho rahi hain par end mein clear **"Follow Trigger"** ya profile optimization lacking hai.

### 🚨 Platform Error: Facebook Recent Posts Data Missing
* **Issue:** Facebook section mein `recent_posts` array bilkul empty (`[]`) aa raha hai.
* **Exact Cause:** Facebook Graph API token mein `pages_read_user_content` / `read_insights` permission missing hai ya fir recent posts API feed ke zariye push/fetch nahi ho pa rahi hain.
* **Quick Fix:** 
  1. Meta Business Suite par jaakar API Access Token ko re-authenticate karein.
  2. Access Token permissions mein `pages_read_engagement` aur `pages_read_user_content` add karke endpoint test karein.

---

## 4. Next 7 Days Action Plan

YouTube over-posting ko roko (Daily max 1-2 high quality posts) aur Instagram par conversion par dhyan do. Below are **5 Concrete Video/Reel Ideas** based on top-performing patterns:

### 🎬 5 Actionable Video / Reel Ideas

#### Idea 1: Health Glitch (Top Winner Angle)
* **Title:** "Mobile Screen Se Raat Ki Neend Kyun Udti Hai? 📱💤 Melatonin Glitch #shorts"
* **Exact Hook:** *"Kya aapko bhi bed par jaane ke 2 ghante baad tak neend nahi aati? Aapka dimaag ek chemical glitch se guzar raha hai!"*
* **Best Posting Time:** 8:30 PM - 9:30 PM

#### Idea 2: Hidden Daily Danger (ATM Bill Pattern)
* **Title:** "Garm Paani Ki Plastic Bottle Se Cancer Khatra? 🍼⚠️ Microplastics Secret #shorts"
* **Exact Hook:** *"Gadi mein rakhi garm paani ki bottle peene se pehle ye warning zaroor sunlo!"*
* **Best Posting Time:** 1:30 PM - 2:30 PM

#### Idea 3: High-Share Debate (Gym vs Diet Pattern)
* **Title:** "Black Coffee vs Green Tea: Weight Loss Ke Liye Kaun Sa Behtar Hai? ☕🍵 #shorts"
* **Exact Hook:** *"Fat loss ke liye konsa zyada fast kaam karta hai? Proof ke saath dekho!"*
* **Best Posting Time:** 8:00 AM - 9:00 AM

#### Idea 4: Business/Everyday Curiosity (Blue Seats Pattern)
* **Title:** "Shopping Mall Mein Khidkiyan Aur Ghadi Kyun Nahi Hoti? 🛍️🕵️ Mind Trick #shorts"
* **Exact Hook:** *"Mall waale aapse zyada paise kharch karwane ke liye ye 2 psychological tricks use karte hain!"*
* **Best Posting Time:** 6:00 PM - 7:00 PM

#### Idea 5: Tech Curiosity & Habit
* **Title:** "Raat Bhar Phone Charge Par Chhodne Se Battery Kharab Hoti Hai? 🔌🔋 #shorts"
* **Exact Hook:** *"Kya aap bhi raat ko phone charging par laga kar so jaate ho? Sachai jaan lo!"*
* **Best Posting Time:** 10:00 PM - 10:30 PM

---

### 💡 Tactical Growth Fixes for Next Week:
1. **Instagram Follow Call-To-Action:** Har Reel ke last 3 seconds mein onscreen text aur voiceover add karo: *"Aise hi daily mind-blowing facts ke liye `@overthinking_seeker` ko abhi follow karein!"*
2. **YouTube Frequency Reset:** 1 din mein 5-6 Shorts post karna band karke sirf **1 High-Quality Short per day** post karein taaki YouTube feed pump karna dobara shuru kare.