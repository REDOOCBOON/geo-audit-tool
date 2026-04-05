# My GEO Audit API

I built this for a project. It checks any website and tells you what kind of content it is, then gives you the code for AI search engines.

## How I built it (the journey)

**Version 1 - Just rules**
I started with simple if-else statements. If page has "$" or "price" → Product. If it has dates or "author" → Article. Everything else → Organization.

This worked but had a problem. Some pages (like consulting services) don't have prices or dates. My rules called them "Organization" which is too vague.

**Version 2 - Added AI**
I added a free AI from Hugging Face. Now my system works like this:

1. Rules run first (fast, free)
2. If rules are >70% confident → done, use rules
3. If rules are confused (<70% confident) → call AI

The AI only runs for tricky pages. Most pages are handled by simple rules.

## What you need to run this

- Python 3.8+
- FastAPI, BeautifulSoup, requests
- Hugging Face account (free, no credit card)

## Setup (copy paste these)

```bash
# Make folder
mkdir geo-api && cd geo-api

# Virtual environment
python3 -m venv venv
source venv/bin/activate

# Install
pip install fastapi uvicorn requests beautifulsoup4 huggingface-hub

# Get free token from huggingface.co (takes 2 minutes)
# Then add it to main.py

# Run
uvicorn main:app --reload