# StoryScanner - Render.com Deployment Guide

## 📋 Pre-Deployment Checklist

Your StoryScanner app is now ready for deployment! Here's what we've prepared:

✅ `requirements.txt` - All Python dependencies listed
✅ `render.yaml` - Render configuration file
✅ `.gitignore` - Protects sensitive data from being committed
✅ Environment variable support for API key
✅ Production-ready Flask configuration

## 🚀 Deployment Steps

### Step 1: Create a GitHub Repository

1. **Initialize Git in your project folder:**
   ```bash
   cd /Users/evanshirsch/Desktop/Claude
   git init
   git add .
   git commit -m "Initial commit: StoryScanner ready for deployment"
   ```

2. **Create a new repository on GitHub:**
   - Go to https://github.com/new
   - Name it something like `storyscanner` or `nbc-storyscanner`
   - Make it **Private** (to protect your API key during setup)
   - DON'T initialize with README, .gitignore, or license (we already have these)
   - Click "Create repository"

3. **Push your code to GitHub:**
   ```bash
   git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO_NAME.git
   git branch -M main
   git push -u origin main
   ```

### Step 2: Deploy on Render.com

1. **Create a Render account:**
   - Go to https://render.com
   - Sign up with your GitHub account (easiest option)

2. **Create a new Web Service:**
   - Click "New +" button in the top right
   - Select "Web Service"
   - Click "Connect" next to your GitHub repository
   - If you don't see it, click "Configure account" to give Render access

3. **Configure your service:**
   - **Name:** `storyscanner` (or whatever you prefer)
   - **Region:** Choose closest to you (e.g., Oregon/Ohio/Frankfurt)
   - **Branch:** `main`
   - **Root Directory:** (leave blank)
   - **Runtime:** Python 3
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn story_scanner_web_v2:app`
   - **Instance Type:** Free (or paid if you want it to stay awake)

4. **Add Environment Variables:**
   - Scroll down to "Environment Variables"
   - Click "Add Environment Variable"
   - Add these three variables:

   | Key | Value |
   |-----|-------|
   | `GEMINI_API_KEY` | `AIzaSyBzL93ruJCdNcx84eTF-34GPyT_fGO4m2s` |
   | `HOST` | `0.0.0.0` |
   | `PORT` | `10000` |

5. **Deploy:**
   - Click "Create Web Service"
   - Render will automatically build and deploy your app
   - This takes 2-5 minutes

6. **Get your URL:**
   - Once deployed, you'll see a URL like: `https://storyscanner.onrender.com`
   - That's your live app! 🎉

## 🔧 Post-Deployment

### Testing Your Live App

1. Visit your Render URL (e.g., `https://storyscanner.onrender.com`)
2. Try running a scan with different filters
3. Test the dark mode, zoom features, etc.

### Important Notes About Free Tier

⚠️ **Render's free tier spins down after 15 minutes of inactivity**
- First request after spin-down takes 30-60 seconds to wake up
- Scans take a few minutes anyway, so this might be fine for your use case
- To keep it always awake, upgrade to paid ($7/month)

### Making Updates

After deployment, any time you want to make changes:

```bash
# Make your changes to the code
git add .
git commit -m "Description of changes"
git push

# Render will automatically detect the push and redeploy (takes 2-3 minutes)
```

## 🔒 Security Best Practices

1. **Keep your API key secret:**
   - Never share your Render URL publicly with the API key exposed
   - Consider regenerating your Gemini API key if you shared it publicly
   - Make your GitHub repo private

2. **Monitor usage:**
   - Check your Gemini API usage at https://makersuite.google.com/app/apikey
   - Free tier has daily limits

3. **Optional - Add authentication:**
   - If you want to password-protect your app, let me know and I can add basic auth

## 🐛 Troubleshooting

### App won't start
- Check Render logs (click "Logs" tab in your service)
- Most common issue: Missing environment variable

### Scans failing
- Check if Gemini API key is set correctly
- Verify NBC station websites are accessible
- Check Render logs for specific errors

### Slow performance
- Free tier has limited resources
- Consider upgrading to paid tier ($7/month) for better performance

## 📊 Monitoring

In the Render dashboard you can:
- View live logs
- See deployment history
- Monitor resource usage
- Check uptime

## 💰 Cost Breakdown

- **Render Free Tier:** $0/month
  - 750 hours/month free
  - Spins down after 15 min inactivity
  - Perfect for personal use

- **Render Starter:** $7/month
  - Always awake
  - Better performance
  - Recommended if you use it frequently

- **Gemini API:** Currently free
  - 60 requests per minute
  - Check limits at https://ai.google.dev/pricing

## 🎉 You're Done!

Your StoryScanner is now live on the internet! Share the URL with colleagues and enjoy your NBC newsroom pipeline.

---

**Need help?** Check Render's docs at https://render.com/docs or let me know if you hit any issues!
