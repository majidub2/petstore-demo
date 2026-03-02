# PetStore with AI Chatbot

E-commerce pet store with integrated AI chatbot powered by AWS Bedrock (Claude).

## Features

✅ **AI Chatbot Assistant**
- Powered by AWS Bedrock Claude
- Helps customers find products
- Answers product questions
- Shows product recommendations with "Add to Cart" buttons
- Conversation history maintained

✅ **Product Catalog**
- Reads from DynamoDB (EnrichedPetProducts table)
- 20 pet products across 4 categories
- Reviews and ratings
- Real-time stock status

✅ **GEO/AI Discovery Files**
- sitemap.xml
- llms.txt
- robots.txt

---

## Architecture

```
Frontend (Next.js/React)
├── Chat Widget Component
├── Product Display
└── Calls Backend API

Backend (FastAPI)
├── /api/chat - Chatbot endpoint
├── /api/products - Product listing
└── Reads from DynamoDB

AWS Services
├── DynamoDB - EnrichedPetProducts table
└── Bedrock - Claude AI model
```

---

## Prerequisites

- Python 3.12
- Node.js 18+
- AWS Account with:
  - DynamoDB table: `EnrichedPetProducts`
  - Bedrock access (Claude 3 Sonnet)
  - IAM permissions for both

---

## Quick Start

### 1. Backend Setup

```bash
cd backend

# Create virtual environment
python3.12 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run backend
uvicorn main:app --reload --host 0.0.0.0 --port 8003
```

Backend runs on: http://localhost:8003

### 2. Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

# Run development server
npm run dev
```

Frontend runs on: http://localhost:3000

---

## Deployment to EC2

### Backend Deployment

```bash
# On EC2
cd /home/ubuntu/apps/petstore/backend

# Create venv
python3.12 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Create systemd service
sudo nano /etc/systemd/system/petstore-backend.service
```

**Service file:**
```ini
[Unit]
Description=PetStore Backend with Chatbot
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

```bash
sudo systemctl daemon-reload
sudo systemctl start petstore-backend
sudo systemctl enable petstore-backend
```

### Frontend Deployment

```bash
cd /home/ubuntu/apps/petstore/frontend

# Install and build
npm install
npm run build

# Run with PM2
pm2 start npm --name "petstore-frontend" -- start
pm2 save
pm2 startup
```

---

## IAM Permissions

**EC2 Instance Role needs:**
- AmazonDynamoDBFullAccess (or read access to EnrichedPetProducts)
- Bedrock InvokeModel permission

**Policy for Bedrock:**
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "bedrock:InvokeModel",
      "Resource": "arn:aws:bedrock:*:*:model/anthropic.claude-3-sonnet-20240229-v1:0"
    }
  ]
}
```

---

## Using the Chatbot

### From the Website

1. Visit http://13.51.228.104/
2. Click the chat button (bottom right)
3. Ask questions like:
   - "What's the best food for a senior cat?"
   - "I need toys for my puppy"
   - "Show me hamster food"
4. Bot will recommend products with Add to Cart buttons

### Example Conversations

**User:** "I have a 12-year-old cat, what food do you recommend?"

**Bot:** "For senior cats, I recommend Royal Canin Senior Cat Food - Aging 12+ Formula (£29.99). It's specially formulated for cats aged 12+ with kidney support and easy-to-chew kibble."
- [View Product] [Add to Cart]

---

## API Endpoints

### Chatbot
**POST /api/chat**
```json
{
  "message": "Best senior cat food?",
  "conversation_history": []
}
```

**Response:**
```json
{
  "response": "I recommend Royal Canin Senior Cat...",
  "products": [
    {
      "id": "royal-canin-senior-cat",
      "name": "Royal Canin Senior Cat Food",
      "price": 29.99,
      "rating": 4.7
    }
  ],
  "suggested_actions": ["add_to_cart", "view_product"]
}
```

### Products
**GET /api/products**
- Returns all products from DynamoDB

**GET /api/products/{id}**
- Returns specific product details

---

## Configuration

### Backend (.env)
```
ENV=production
DATABASE_TYPE=dynamodb
DYNAMODB_PRODUCTS_TABLE=EnrichedPetProducts
AWS_REGION=eu-west-2
BACKEND_PORT=8003
FRONTEND_URL=http://localhost:3000
```

### Frontend (next.config.js)
API proxy configured to forward `/api/*` to `http://localhost:8003/api/*`

---

## Troubleshooting

### Chatbot Not Responding

**Check:**
1. Backend logs: `sudo journalctl -u petstore-backend -f`
2. Bedrock permissions: EC2 role has InvokeModel access
3. Region: Bedrock must be available in eu-west-2 or update region

**Test Bedrock access:**
```bash
aws bedrock list-foundation-models --region eu-west-2 | grep claude
```

### Products Not Loading

**Check:**
1. DynamoDB table exists: `EnrichedPetProducts`
2. Table has data: `aws dynamodb scan --table-name EnrichedPetProducts --select COUNT`
3. IAM role attached to EC2

---

## File Structure

```
petstore-with-chatbot/
├── backend/
│   ├── main.py                 # FastAPI app with /api/chat
│   ├── config.py               # DynamoDB configuration
│   ├── load_from_dynamodb.py  # Database loader
│   └── requirements.txt
├── frontend/
│   ├── app/
│   │   ├── page.tsx           # Homepage with chat
│   │   ├── layout.tsx
│   │   └── globals.css
│   ├── components/
│   │   └── ChatWidget.tsx     # AI chat component
│   ├── public/
│   │   ├── sitemap.xml
│   │   ├── llms.txt
│   │   └── robots.txt
│   └── package.json
└── README.md
```

---

## Demo Flow

1. **Show website** - http://13.51.228.104/
2. **Click chat button** - Opens AI assistant
3. **Ask:** "I need food for my senior dog"
4. **Bot responds** with product recommendations
5. **Click "Add to Cart"** on recommended product
6. **Product added** to cart

---

## Cost Estimate

- **DynamoDB:** £0.50/month (pay-per-request)
- **EC2 t3.small:** £16/month
- **Bedrock (Claude 3 Sonnet):** 
  - Input: $0.003/1K tokens
  - Output: $0.015/1K tokens
  - ~£2-5/month for moderate chatbot usage

**Total:** ~£20/month

---

## Support

For questions: support@petstore.com

## License

Private demo project for Infosys
