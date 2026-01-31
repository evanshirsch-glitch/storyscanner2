# 🎬 StoryScanner - NBC O&O Newsroom Pipeline

An AI-powered dashboard that scans NBC owned-and-operated station websites to identify stories with national potential.

## ✨ Features

- **Real-time scanning** of all 11 NBC O&O markets
- **AI-powered analysis** using Google Gemini Pro
- **5-star rating system** evaluating national appeal
- **Smart filtering** by story type (Consumer, Health, Investigative, Crime, Politics, Exclusive)
- **Video detection** with duration display
- **Dark mode** support
- **Accessibility** with text zoom (80-120%)
- **Inline video player** for quick story review
- **Saved favorites** for frequent searches (up to 10)

## 🚀 Quick Start (Local)

```bash
# Install dependencies
pip install -r requirements.txt

# Run the app
python3 story_scanner_web_v2.py

# Open browser to http://localhost:5001
```

## 🌐 Deploy to Render.com

See **[DEPLOYMENT.md](DEPLOYMENT.md)** for complete step-by-step instructions.

**Quick summary:**
1. Push code to GitHub
2. Connect GitHub to Render.com
3. Add environment variables (GEMINI_API_KEY, HOST, PORT)
4. Deploy!

Your app will be live at `https://your-app-name.onrender.com`

## 🎯 How It Works

1. **Scans** homepage and news sections of NBC O&O websites
2. **Extracts** story metadata (title, description, video, publish time)
3. **Analyzes** with AI using 10-point editorial framework
4. **Rates** each story 1-5 stars based on cross-market appeal
5. **Displays** results with filtering, sorting, and video playback

## 🏛️ NBC O&O Markets Covered

- New York (WNBC)
- Los Angeles (KNBC)
- Chicago (WMAQ)
- Philadelphia (WCAU)
- Dallas-Fort Worth (KXAS)
- Bay Area (KNTV)
- Washington DC (WRC)
- Miami (WTVJ)
- Boston (WBTS)
- San Diego (KNSD)
- Connecticut (WVIT)

## 📊 Editorial Framework

The AI evaluates stories based on:
- Universal human experiences
- Trend indicators ("canary in coal mine")
- "It could be you" factor
- Systemic failures
- Injustice & accountability
- Money in your pocket
- Safety & security threats
- Cultural zeitgeist
- Aspirational/cautionary tales
- Investigative/exclusive value

## 🔧 Tech Stack

- **Backend:** Python, Flask
- **AI:** Google Gemini Pro
- **Scraping:** BeautifulSoup, Requests
- **Frontend:** Vanilla JavaScript, Modern CSS
- **Fonts:** Google Fonts (Inter)
- **Deployment:** Render.com (or any Python host)

## 📝 License

Built for NBC News internal use.

## 🤝 Contributing

This is a personal/internal project. For questions or issues, contact the developer.

---

**Made with ❤️ for NBC News**
