# 🚀 BloodBuddy Deployment Guide

## Overview
- **Backend**: Render (FastAPI + Python)
- **Frontend**: Firebase Hosting (React)
- **Database**: MongoDB Atlas

---

## 📦 Step 1: Deploy Backend to Render

### 1.1 Push Backend to GitHub
First, create a separate repository for the backend or use a monorepo:

```bash
# Option A: Separate repo for backend
cd backend
git init
git add .
git commit -m "Initial backend commit"
git remote add origin https://github.com/YOUR_USERNAME/bloodbuddy-api.git
git push -u origin main
```

### 1.2 Create Render Account
1. Go to [render.com](https://render.com) and sign up
2. Connect your GitHub account

### 1.3 Deploy on Render
1. Click **"New +"** → **"Web Service"**
2. Connect your GitHub repository
3. Configure the service:
   - **Name**: `bloodbuddy-api`
   - **Environment**: `Python 3`
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `uvicorn main:app --host 0.0.0.0 --port $PORT`

### 1.4 Add Environment Variables on Render
Go to **Environment** tab and add:

| Key | Value |
|-----|-------|
| `MONGODB_URI` | `mongodb+srv://YOUR_USER:YOUR_PASS@cluster.mongodb.net/` |
| `DATABASE_NAME` | `bloodbuddy` |
| `FRONTEND_URL` | `https://YOUR-APP.web.app` |
| `PYTHON_VERSION` | `3.11.0` |

### 1.5 Get Your Backend URL
After deployment, Render will give you a URL like:
```
https://bloodbuddy-api.onrender.com
```

**Save this URL** - you'll need it for the frontend!

---

## 🔥 Step 2: Deploy Frontend to Firebase

### 2.1 Install Firebase CLI
```bash
npm install -g firebase-tools
```

### 2.2 Login to Firebase
```bash
firebase login
```

### 2.3 Create Firebase Project
1. Go to [Firebase Console](https://console.firebase.google.com)
2. Click **"Add Project"**
3. Name it `bloodbuddy-app` (or your preferred name)
4. Disable Google Analytics (optional)
5. Click **"Create Project"**

### 2.4 Initialize Firebase in Project
```bash
cd /Users/anuragdineshrokade/Downloads/BloodBuddy-main
firebase init hosting
```

Select:
- Use existing project → select `bloodbuddy-app`
- Public directory: `build`
- Single-page app: `Yes`
- Don't overwrite index.html

### 2.5 Update Environment Variable
Edit `.env.production` with your Render backend URL:
```bash
REACT_APP_API_URL=https://bloodbuddy-api.onrender.com
```

### 2.6 Build the React App
```bash
npm run build
```

### 2.7 Deploy to Firebase
```bash
firebase deploy --only hosting
```

### 2.8 Get Your Frontend URL
Firebase will give you URLs like:
```
✔ Hosting URL: https://bloodbuddy-app.web.app
✔ Hosting URL: https://bloodbuddy-app.firebaseapp.com
```

---

## 🔄 Step 3: Update CORS (Important!)

After getting your Firebase URL, update Render environment:

1. Go to Render Dashboard → Your Service → Environment
2. Update `FRONTEND_URL` to your Firebase URL:
   ```
   FRONTEND_URL=https://bloodbuddy-app.web.app
   ```
3. Click **Save Changes** (service will redeploy)

---

## 🗄️ Step 4: Setup MongoDB Atlas (If needed)

### 4.1 Create MongoDB Atlas Account
1. Go to [MongoDB Atlas](https://www.mongodb.com/atlas)
2. Create free account
3. Create a new cluster (free tier M0)

### 4.2 Configure Database Access
1. Go to **Database Access**
2. Add a new database user with password

### 4.3 Configure Network Access
1. Go to **Network Access**
2. Click **"Add IP Address"**
3. Select **"Allow Access from Anywhere"** (0.0.0.0/0)

### 4.4 Get Connection String
1. Go to **Database** → **Connect**
2. Choose **"Connect your application"**
3. Copy the connection string:
   ```
   mongodb+srv://USERNAME:PASSWORD@cluster.mongodb.net/
   ```

### 4.5 Update Render Environment
Add this connection string to Render's `MONGODB_URI` variable.

---

## ✅ Verification Checklist

### Backend (Render)
- [ ] Service deployed successfully
- [ ] Health check: `https://bloodbuddy-api.onrender.com/health`
- [ ] API docs: `https://bloodbuddy-api.onrender.com/docs`

### Frontend (Firebase)
- [ ] App accessible at Firebase URL
- [ ] Can search for donors
- [ ] Map displays correctly
- [ ] Donor registration works

---

## 🔧 Troubleshooting

### CORS Errors
If you see CORS errors in browser console:
1. Make sure `FRONTEND_URL` is set correctly on Render
2. Verify the URL includes `https://`
3. Redeploy the backend after changing environment variables

### MongoDB Connection Issues
1. Check if IP whitelist includes `0.0.0.0/0`
2. Verify username/password in connection string
3. Make sure database name matches

### Build Errors on Render
1. Check Python version is 3.11
2. Verify requirements.txt has all dependencies
3. Check Render logs for specific errors

### Firebase Deploy Issues
1. Run `npm run build` before deploying
2. Make sure `build` folder exists
3. Check firebase.json configuration

---

## 📱 Quick Commands Reference

```bash
# Build frontend
npm run build

# Deploy frontend to Firebase
firebase deploy --only hosting

# View Firebase hosting info
firebase hosting:channel:list

# Test backend locally
cd backend
uvicorn main:app --reload

# View Render logs
# Go to Render Dashboard → Your Service → Logs
```

---

## 🌐 Your Production URLs

After deployment, your app will be available at:

| Service | URL |
|---------|-----|
| Frontend | `https://bloodbuddy-app.web.app` |
| Backend API | `https://bloodbuddy-api.onrender.com` |
| API Docs | `https://bloodbuddy-api.onrender.com/docs` |

---

## 💡 Tips

1. **Free Tier Limits**: Render free tier sleeps after 15 min of inactivity. First request may take 30-60 seconds.

2. **Custom Domain**: Both Firebase and Render support custom domains in their dashboards.

3. **CI/CD**: Push to GitHub automatically redeploys both services.

4. **Monitoring**: Use Render's built-in metrics and Firebase Analytics.

Happy Deploying! 🎉
