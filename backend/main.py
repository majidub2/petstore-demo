"""
PetStore POC - Backend API Server with AI Chatbot

Run with: uvicorn main:app --reload --host 0.0.0.0 --port 8003
"""
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Optional, Dict, Any
from pydantic import BaseModel
import json
import boto3
from pathlib import Path

# Import configuration
from config import settings

# Import DynamoDB loader
if settings.DATABASE_TYPE.value == 'dynamodb':
    from load_from_dynamodb import load_products_from_dynamodb
    PRODUCTS_CACHE = load_products_from_dynamodb()
else:
    # Fallback to JSON
    def load_products():
        products_path = Path(settings.PRODUCTS_JSON_PATH)
        if not products_path.exists():
            products_path = Path("../data/products.json")
        with open(products_path, 'r') as f:
            return json.load(f)
    PRODUCTS_CACHE = load_products()

# Bedrock client for chatbot
bedrock = boto3.client("bedrock-runtime", region_name=settings.AWS_REGION)

# ===== APPLICATION INITIALIZATION =====

app = FastAPI(
    title="PetStore API with AI Chatbot",
    description="AI-ready e-commerce API for PetStore",
    version="2.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_URL, "http://localhost:3000", "http://localhost:3001"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ===== MODELS =====

class ChatMessage(BaseModel):
    message: str
    conversation_history: Optional[List[Dict[str, str]]] = []

class ChatResponse(BaseModel):
    response: str
    products: Optional[List[Dict]] = []
    suggested_actions: Optional[List[str]] = []

# ===== CHATBOT ENDPOINT =====

@app.post("/api/chat", response_model=ChatResponse)
async def chat(chat_message: ChatMessage):
    """
    AI-powered chatbot that helps users find products and answers questions
    
    Uses AWS Bedrock (Claude) to:
    - Answer product questions
    - Recommend products from catalog
    - Help users make purchasing decisions
    """
    
    # Build context with product catalog
    catalog_text = "Our current products in stock:\n\n"
    
    # Organize by category
    categories = {}
    for product in PRODUCTS_CACHE:
        cat = product.get('category', 'other')
        if cat not in categories:
            categories[cat] = []
        categories[cat].append(product)
    
    # Build catalog by category
    for category, products in categories.items():
        category_name = category.replace('_', ' ').title()
        catalog_text += f"**{category_name}:**\n"
        for product in products[:5]:  # Max 5 per category
            name = product.get('name', 'Unknown')
            price = product.get('price', 0)
            in_stock = product.get('in_stock', True)
            stock_status = "In stock" if in_stock else "Out of stock"
            catalog_text += f"- {name} - £{price} ({stock_status})\n"
        catalog_text += "\n"
    
    # Build conversation for Claude
    system_prompt = f"""You are a helpful pet store assistant. Help customers find the perfect products for their pets.

{catalog_text}

Guidelines:
- Be friendly, knowledgeable, and concise
- Ask about pet type (cat/dog/fish/hamster), age, size, and specific needs
- Recommend specific products from our catalog by exact name
- Mention the price when recommending products
- If a product is out of stock, suggest alternatives
- Keep responses to 2-4 sentences
- Use natural, conversational language
- If unsure about a pet's needs, ask clarifying questions

Example responses:
- "For a senior cat, I'd recommend Royal Canin Senior Cat Food at £29.99. It's specially formulated for older cats."
- "What size is your dog? That helps me recommend the right food portions and toy sizes."
- "The KONG Classic Dog Toy (£12.99) is perfect for active dogs - it's durable and great for fetch!"
"""
    
    # Prepare messages for Claude
    messages = []
    
    # Add conversation history
    for msg in chat_message.conversation_history:
        messages.append({
            "role": msg["role"],
            "content": msg["content"]
        })
    
    # Add current message
    messages.append({
        "role": "user",
        "content": chat_message.message
    })
    
    try:
        # Call Bedrock (Claude)
        response = bedrock.invoke_model(
            modelId="anthropic.claude-3-7-sonnet-20250219-v1:0",
            body=json.dumps({
                "anthropic_version": "bedrock-2023-05-31",
                "max_tokens": 1024,
                "system": system_prompt,
                "messages": messages
            })
        )
        
        # Parse response
        response_body = json.loads(response['body'].read())
        bot_response = response_body['content'][0]['text']
        
        # Find mentioned products
        mentioned_products = []
        for product in PRODUCTS_CACHE:
            product_name = product.get('name', '').lower()
            if product_name and product_name in bot_response.lower():
                mentioned_products.append({
                    "id": product.get('id') or product.get('product_id'),
                    "name": product.get('name'),
                    "price": product.get('price'),
                    "image": product.get('image_url'),
                    "rating": product.get('average_rating')
                })
        
        return ChatResponse(
            response=bot_response,
            products=mentioned_products[:3],  # Max 3 products
            suggested_actions=["add_to_cart", "view_product"] if mentioned_products else []
        )
        
    except Exception as e:
        print(f"Bedrock error: {e}")
        # Fallback response
        return ChatResponse(
            response="I'm having trouble connecting right now. Please try asking about specific pet types (cat, dog, fish, hamster) or browse our catalog!",
            products=[],
            suggested_actions=[]
        )

# ===== EXISTING PRODUCT ENDPOINTS =====

@app.get("/")
async def root():
    """API root"""
    return {
        "name": "PetStore API with AI Chatbot",
        "version": "2.0.0",
        "status": "running",
        "features": ["products", "search", "ai_chatbot"],
        "documentation": "/docs"
    }

@app.get("/api/products")
async def list_products(
    category: Optional[str] = Query(None),
    pet_type: Optional[str] = Query(None),
    in_stock: Optional[bool] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100)
):
    """List all products with optional filtering"""
    products = PRODUCTS_CACHE.copy()
    
    # Apply filters
    if category:
        products = [p for p in products if p.get('category') == category]
    if pet_type:
        products = [p for p in products if p.get('pet_type') == pet_type]
    if in_stock is not None:
        products = [p for p in products if p.get('in_stock') == in_stock]
    
    # Pagination
    total = len(products)
    products = products[skip:skip + limit]
    
    return products

@app.get("/api/products/{product_id}")
async def get_product(product_id: str):
    """Get detailed information about a specific product"""
    # Handle both 'id' and 'product_id' fields
    product = next(
        (p for p in PRODUCTS_CACHE if p.get('id') == product_id or p.get('product_id') == product_id),
        None
    )
    
    if not product:
        raise HTTPException(
            status_code=404,
            detail=f"Product '{product_id}' not found"
        )
    
    return product

# ===== STARTUP EVENT =====

@app.on_event("startup")
async def startup_event():
    """Run when application starts"""
    print("\n" + "="*60)
    print("PetStore API Server with AI Chatbot Starting")
    print("="*60)
    print(f"Environment: {settings.ENV.value}")
    print(f"Database: {settings.DATABASE_TYPE.value}")
    print(f"Products loaded: {len(PRODUCTS_CACHE)}")
    print(f"AI Chatbot: Enabled (AWS Bedrock Claude)")
    print(f"API Documentation: http://localhost:{settings.BACKEND_PORT}/docs")
    print("="*60 + "\n")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=settings.BACKEND_PORT,
        reload=True,
        log_level=settings.LOG_LEVEL.lower()
    )
