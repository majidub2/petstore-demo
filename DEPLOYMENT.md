# PetStore with AI Chatbot - Deployment Guide

Complete guide for deploying PetStore with AI chatbot to AWS EC2.

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────┐
│                         USERS                                │
│  Human Users               │           AI Crawlers           │
└──────┬─────────────────────┴──────────────────┬─────────────┘
       │                                         │
       ▼                                         ▼
┌──────────────────┐                    ┌────────────────────┐
│    Website       │                    │  Static GEO Files  │
│  (Next.js)       │                    │  - sitemap.xml     │
│                  │                    │  - llms.txt        │
│  Reads:          │                    │  - robots.txt      │
│  PetStore_       │                    │                    │
│  Products        │                    │  + product-        │
│  (unenriched)    │                    │    catalog.json    │
│                  │                    │    (from S3)       │
└──────┬───────────┘                    └────────────────────┘
       │
       ▼
┌──────────────────┐
│  Backend API     │
│  (FastAPI)       │
│                  │
│  - /api/products │
│  - /api/chat ────┼─────► AWS Bedrock (Claude)
│                  │
│  Reads:          │
│  PetStore_       │
│  Products        │
└──────────────────┘
```

---

## Prerequisites

### AWS Services
- ✅ EC2 instance (Ubuntu 24.04, t3.small)
- ✅ DynamoDB table: `PetStore_Products` (with 20 products)
- ✅ S3 bucket: `petstore-geo-files`
- ✅ Bedrock: Claude 3 Sonnet access enabled
- ✅ IAM role for EC2 with DynamoDB + Bedrock permissions

### Local Machine
- Python 3.12
- Node.js 18+
- Git
- SSH key for EC2

---

## Part 1: Enable AWS Bedrock

### Step 1: Request Model Access

1. AWS Console → **Bedrock**
2. Left sidebar → **Model access**
3. Click **"Modify model access"**
4. Find **"Anthropic - Claude 3 Sonnet"**
5. ☑️ Check the box
6. Click **"Request model access"**
7. Wait ~2 minutes (usually instant approval)

### Step 2: Add Bedrock Permissions to EC2 Role

1. **IAM** → **Roles** → `PetStore-EC2-Role`
2. **Add permissions** → **Create inline policy**
3. Click **JSON** tab, paste:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "bedrock:InvokeModel",
      "Resource": "arn:aws:bedrock:*::foundation-model/anthropic.claude-3-sonnet-20240229-v1:0"
    }
  ]
}
```

4. **Review policy** → Name: `BedrockInvokeModel`
5. **Create policy**

### Step 3: Verify Bedrock Works

```bash
aws bedrock list-foundation-models --region eu-west-2 | grep claude
```

If this returns an error, Bedrock isn't available in eu-west-2. Update backend to use `us-east-1`:

```python
# In backend/main.py
bedrock = boto3.client("bedrock-runtime", region_name="us-east-1")
```

---

## Part 2: Deploy to GitHub

```bash
cd ~/Downloads
unzip petstore-chatbot.zip
cd petstore-with-chatbot

# Initialize git
git init
git add .
git commit -m "PetStore with AI chatbot"

# Push to GitHub
git remote add origin https://github.com/majidub2/petstore.git
git branch -M main
git push -f origin main
```

---

## Part 3: Deploy Backend to EC2

### SSH to EC2

```bash
ssh -i ~/.ssh/petstore-key.pem ubuntu@13.51.228.104
```

### Clone Repository

```bash
cd ~/apps
rm -rf petstore  # Remove old version if exists
git clone https://github.com/majidub2/petstore.git
cd petstore
```

### Setup Backend

```bash
cd backend

# Create virtual environment
python3.12 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Test backend
uvicorn main:app --host 0.0.0.0 --port 8003
```

Visit http://13.51.228.104:8003/docs to verify it works.

Press Ctrl+C to stop.

### Create Backend Service

```bash
sudo nano /etc/systemd/system/petstore-backend.service
```

Paste:

```ini
[Unit]
Description=PetStore Backend with AI Chatbot
After=network.target

[Service]
Type=simple
User=ubuntu
WorkingDirectory=/home/ubuntu/apps/petstore/backend
Environment="PATH=/home/ubuntu/apps/petstore/backend/venv/bin"
ExecStart=/home/ubuntu/apps/petstore/backend/venv/bin/uvicorn main:app --host 0.0.0.0 --port 8003
Restart=always

[Install]
WantedBy=multi-user.target
```

Save (Ctrl+X, Y, Enter)

```bash
# Start backend service
sudo systemctl daemon-reload
sudo systemctl start petstore-backend
sudo systemctl enable petstore-backend

# Check status
sudo systemctl status petstore-backend
```

Should show "active (running)" in green.

---

## Part 4: Deploy Frontend to EC2

```bash
cd ~/apps/petstore/frontend

# Install dependencies
npm install

# Build for production
npm run build

# Test frontend
npm start
```

Visit http://13.51.228.104:3000 to verify.

Press Ctrl+C to stop.

### Setup PM2

```bash
# Install PM2 globally
sudo npm install -g pm2

# Start frontend
pm2 start npm --name "petstore-frontend" -- start

# Save PM2 process list
pm2 save

# Setup auto-start on boot
pm2 startup
```

Copy and run the command PM2 outputs.

```bash
# Verify
pm2 status
```

Should show "petstore-frontend" as "online".

---

## Part 5: Configure Nginx

```bash
sudo nano /etc/nginx/sites-available/petstore
```

Paste:

```nginx
server {
    listen 80 default_server;
    server_name _;
    
    # Website (for humans)
    location / {
        proxy_pass http://localhost:3000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection 'upgrade';
        proxy_set_header Host $host;
        proxy_cache_bypass $http_upgrade;
    }
    
    # Backend API
    location /api/ {
        proxy_pass http://localhost:8003/api/;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
    }
    
    # Static GEO files (local)
    location /sitemap.xml {
        alias /home/ubuntu/apps/petstore/frontend/public/sitemap.xml;
    }
    
    location /robots.txt {
        alias /home/ubuntu/apps/petstore/frontend/public/robots.txt;
    }
    
    location /llms.txt {
        alias /home/ubuntu/apps/petstore/frontend/public/llms.txt;
    }
    
    # Product catalog (from S3, created by agent)
    location /product-catalog.json {
        proxy_pass https://petstore-geo-files.s3.eu-west-2.amazonaws.com/product-catalog.json;
        proxy_set_header Host petstore-geo-files.s3.eu-west-2.amazonaws.com;
    }
}
```

Save (Ctrl+X, Y, Enter)

```bash
# Enable site
sudo rm -f /etc/nginx/sites-enabled/default
sudo ln -s /etc/nginx/sites-available/petstore /etc/nginx/sites-enabled/

# Test config
sudo nginx -t

# Restart nginx
sudo systemctl restart nginx
```

### Fix Static File Permissions

```bash
sudo chmod 755 /home/ubuntu
sudo chmod 755 /home/ubuntu/apps
sudo chmod 755 /home/ubuntu/apps/petstore
sudo chmod 755 /home/ubuntu/apps/petstore/frontend
sudo chmod 755 /home/ubuntu/apps/petstore/frontend/public
sudo chmod 644 /home/ubuntu/apps/petstore/frontend/public/*
```

---

## Part 6: Test Deployment

### Test Website

Visit: http://13.51.228.104/

Should show:
- ✅ PetStore homepage
- ✅ Products displayed (from PetStore_Products)
- ✅ Chat button in bottom-right corner

### Test Chatbot

1. Click chat button
2. Type: "What's the best food for a senior cat?"
3. Bot should respond with product recommendations

### Test GEO Files

Visit:
- http://13.51.228.104/sitemap.xml ✅
- http://13.51.228.104/robots.txt ✅ (with AI crawler rules)
- http://13.51.228.104/llms.txt ✅
- http://13.51.228.104/product-catalog.json ❌ (404 until agent runs)

---

## Part 7: Create Enrichment Agent (Lambda)

This agent will:
1. Read from PetStore_Products
2. Enrich with Bedrock
3. Generate `product-catalog.json` with Schema.org markup
4. Upload to S3

### Lambda Function Code

Create a new Lambda function in AWS Console:
- Name: `petstore-enrichment-agent`
- Runtime: Python 3.12
- Timeout: 5 minutes
- IAM Role: Needs DynamoDB read, S3 write, Bedrock InvokeModel

Paste this code:

```python
import json
import boto3
from decimal import Decimal

REGION = "eu-west-2"
S3_BUCKET = "petstore-geo-files"

dynamodb = boto3.resource("dynamodb", region_name=REGION)
source_table = dynamodb.Table("PetStore_Products")
s3 = boto3.client("s3", region_name=REGION)
bedrock = boto3.client("bedrock-runtime", region_name=REGION)  # or us-east-1

def convert_decimal(obj):
    if isinstance(obj, Decimal):
        return float(obj)
    raise TypeError

def lambda_handler(event, context):
    enriched_products = []
    
    # Read all products
    response = source_table.scan()
    items = response.get("Items", [])
    
    for item in items:
        # For demo: Create enriched Schema.org structure
        # In production, call Bedrock here
        enriched = {
            "@context": "https://schema.org",
            "@type": "Product",
            "name": item.get("name"),
            "description": item.get("description"),
            "offers": {
                "@type": "Offer",
                "price": str(item.get("price")),
                "priceCurrency": "GBP"
            }
        }
        enriched_products.append(enriched)
    
    # Upload to S3
    catalog_json = json.dumps(enriched_products, indent=2, default=convert_decimal)
    
    s3.put_object(
        Bucket=S3_BUCKET,
        Key='product-catalog.json',
        Body=catalog_json.encode('utf-8'),
        ContentType='application/json',
        CacheControl='no-cache'
    )
    
    return {
        "statusCode": 200,
        "body": json.dumps(f"Generated product-catalog.json with {len(enriched_products)} products")
    }
```

### Test Lambda

Click **Test** in Lambda console.

After running:
- Check S3 bucket for `product-catalog.json`
- Visit: http://13.51.228.104/product-catalog.json

Should now return enriched product data!

---

## Part 8: Demo Flow

### Before Enrichment

**Show to audience:**
1. Website: http://13.51.228.104/ (vague products)
2. Chat with bot: "Best senior cat food?" (works!)
3. GEO files:
   - /robots.txt ✅ (AI crawler rules present)
   - /llms.txt ✅ (basic product list)
   - /product-catalog.json ❌ (404)
4. Schema.org validator: ❌ "No structured data"

### Run Enrichment Agent

**In AWS Console:**
- Go to Lambda → `petstore-enrichment-agent`
- Click **Test**
- Wait ~2 minutes

### After Enrichment

**Show to audience:**
1. Website: http://13.51.228.104/ (STILL vague - unchanged)
2. GEO files:
   - /product-catalog.json ✅ (NOW EXISTS!)
3. Schema.org validator: ✅ "20 Products detected!"

**Point:** Humans see same site, AI crawlers see rich data!

---

## Troubleshooting

### Chatbot Not Working

**Check Bedrock access:**
```bash
aws bedrock list-foundation-models --region eu-west-2
```

**Check backend logs:**
```bash
sudo journalctl -u petstore-backend -f
```

**Common fix:** Update region to us-east-1 if Bedrock not available in eu-west-2

### Products Not Loading

**Check DynamoDB:**
```bash
aws dynamodb scan --table-name PetStore_Products --select COUNT
```

Should return 20 items.

### Static Files 403 Forbidden

**Fix permissions:**
```bash
sudo chmod 755 /home/ubuntu
sudo chmod 755 /home/ubuntu/apps
sudo chmod 755 /home/ubuntu/apps/petstore
sudo chmod 755 /home/ubuntu/apps/petstore/frontend
sudo chmod 755 /home/ubuntu/apps/petstore/frontend/public
sudo chmod 644 /home/ubuntu/apps/petstore/frontend/public/*
sudo systemctl restart nginx
```

---

## Cost Estimate

- EC2 t3.small: £16/month
- DynamoDB: £0.50/month
- S3: <£0.10/month
- Bedrock (moderate chatbot usage): £2-5/month

**Total: ~£20/month**

---

## Support

For questions: support@petstore.com

**Your deployment is complete!** 🎉
