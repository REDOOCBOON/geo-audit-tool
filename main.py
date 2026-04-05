from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import requests
from bs4 import BeautifulSoup
from urllib.parse import urlparse
import os
from huggingface_hub import InferenceClient


HF_TOKEN = os.getenv("HF_TOKEN", "")

client = InferenceClient(token=HF_TOKEN)

app = FastAPI(
    title="GEO Audit API with FREE LLM", 
    description="Using Hugging Face's free inference API for smart classification"
)


class URLInput(BaseModel):
    url: str

class AuditResponse(BaseModel):
    page_title: str
    meta_description: str
    headings: dict
    detected_image: str
    recommended_json_ld: dict
    classification_method: str

def rule_based_classification(soup, title, description):
    if soup.find(text=lambda t: t and ("price" in t.lower() or "$" in t)):
        return "Product", 0.9
    
    if soup.find("time") or soup.find(text=lambda t: t and "author" in t.lower()):
        return "Article", 0.85
    
    return "Organization", 0.5


def free_llm_classification(title, description, headings, sample_text):
    
    prompt = f"""You are a GEO (Generative Engine Optimization) expert. 
Analyze this webpage and tell me the BEST Schema.org type.

Page Title: {title}
Meta Description: {description}
Main Headings: {headings}
Sample Content: {sample_text[:800]}

Choose ONE type from these options:
- Product (for items with prices, e-commerce)
- Article (for blog posts, news, reviews)
- Service (for consulting, offerings, appointments)
- Organization (for company pages, about pages)

Respond with ONLY valid JSON like this example:
{{"schema_type": "Product", "confidence": 0.95}}

Do not add any other text outside the JSON."""
    
    try:
        response = client.text_generation(
            prompt,
            model="microsoft/Phi-3-mini-4k-instruct",
            max_new_tokens=100,
            temperature=0.3
        )
        
        import json
        response_text = response.strip()
        
        start = response_text.find('{')
        end = response_text.rfind('}') + 1
        
        if start != -1 and end != 0:
            json_str = response_text[start:end]
            result = json.loads(json_str)
            schema_type = result.get("schema_type", "Organization")
            confidence = result.get("confidence", 0.7)
            return schema_type, confidence
        else:
            return "Organization", 0.5
            
    except Exception as e:
        print(f"⚠️ Free LLM error: {e}")
        return "Organization", 0.5


def get_sample_text(soup, max_length=1200):
    for script in soup(["script", "style"]):
        script.decompose()
    
    text = soup.get_text()
    lines = (line.strip() for line in text.splitlines())
    chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
    text = ' '.join(chunk for chunk in chunks if chunk)
    
    return text[:max_length]


@app.post("/audit", response_model=AuditResponse)
async def geo_audit(input_data: URLInput):
    
    url = input_data.url
    
    if not urlparse(url).scheme:
        raise HTTPException(status_code=400, detail="Invalid URL. Use http:// or https://")
    
    try:
        response = requests.get(url, timeout=10, headers={
            'User-Agent': 'Mozilla/5.0 (compatible; GEOBot/1.0)'
        })
        soup = BeautifulSoup(response.content, 'html.parser')
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Could not fetch URL: {str(e)}")
    
    page_title = soup.title.string.strip() if soup.title else "No Title Found"
    
    meta_tag = soup.find("meta", attrs={"name": "description"})
    meta_description = meta_tag["content"].strip() if meta_tag else ""
    
    headings = {
        "h1": [h.get_text(strip=True) for h in soup.find_all("h1")],
        "h2": [h.get_text(strip=True) for h in soup.find_all("h2")][:3]
    }
    
    img_tag = soup.find("img")
    detected_image = img_tag["src"] if img_tag else "No image found"
    if detected_image.startswith("/") and detected_image != "No image found":
        detected_image = urlparse(url).scheme + "://" + urlparse(url).netloc + detected_image
    
    rule_type, rule_confidence = rule_based_classification(soup, page_title, meta_description)
    
    if rule_confidence >= 0.7:
        schema_type = rule_type
        classification_method = f"✅ Rule-based (confidence: {rule_confidence}) - FREE"
        print(f"[RULES] Used for {url} - confidence: {rule_confidence}")
    else:
        print(f"[LLM] Rules uncertain ({rule_confidence}), calling FREE Hugging Face API...")
        sample_text = get_sample_text(soup)
        llm_type, llm_confidence = free_llm_classification(
            page_title, meta_description, headings, sample_text
        )
        schema_type = llm_type
        classification_method = f"🤖 Hugging Face FREE LLM (confidence: {llm_confidence})"
        print(f"[LLM] Result: {schema_type} with confidence {llm_confidence}")
    
    json_ld_block = {
        "@context": "https://schema.org",
        "@type": schema_type,
        "name": page_title,
        "description": meta_description if meta_description else page_title,
        "url": url,
    }
    
    if detected_image and detected_image != "No image found":
        json_ld_block["image"] = detected_image
    
    if schema_type in ["Product", "Service", "Organization"]:
        json_ld_block["potentialAction"] = {
            "@type": "SearchAction",
            "target": f"{url}/search?q={{search_term_string}}"
        }
    
    json_ld_block = {k: v for k, v in json_ld_block.items() if v is not None}
    
    return AuditResponse(
        page_title=page_title,
        meta_description=meta_description,
        headings=headings,
        detected_image=detected_image,
        recommended_json_ld=json_ld_block,
        classification_method=classification_method
    )



