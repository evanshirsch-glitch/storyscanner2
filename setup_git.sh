#!/bin/bash

echo "🚀 StoryScanner - Git Setup Script"
echo "=================================="
echo ""

# Check if git is initialized
if [ ! -d ".git" ]; then
    echo "📝 Initializing git repository..."
    git init
    echo "✅ Git initialized"
else
    echo "✅ Git already initialized"
fi

echo ""
echo "📦 Adding all files to git..."
git add .

echo ""
echo "💾 Creating initial commit..."
git commit -m "Initial commit: StoryScanner ready for Render.com deployment"

echo ""
echo "=================================="
echo "✅ Local setup complete!"
echo ""
echo "🔸 Next steps:"
echo ""
echo "1. Create a new repository on GitHub:"
echo "   https://github.com/new"
echo ""
echo "2. Name it 'storyscanner' (or whatever you prefer)"
echo ""
echo "3. Make it PRIVATE (to protect your API key)"
echo ""
echo "4. Run these commands (replace YOUR_USERNAME and YOUR_REPO):"
echo ""
echo "   git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO.git"
echo "   git branch -M main"
echo "   git push -u origin main"
echo ""
echo "5. Then follow DEPLOYMENT.md for Render.com setup!"
echo ""
