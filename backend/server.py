from fastapi import FastAPI, APIRouter, Header, HTTPException, Request
from fastapi.responses import StreamingResponse
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional, Dict, Any
import uuid
from datetime import datetime, timezone
import json
from emergentintegrations.llm.chat import LlmChat, UserMessage
from emergentintegrations.llm.gemeni.image_generation import GeminiImageGeneration
import asyncio
import re
import base64

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Emergent LLM key
EMERGENT_LLM_KEY = os.environ['EMERGENT_LLM_KEY']
GEMINI_IMAGE_API_KEY = os.environ['GEMINI_IMAGE_API_KEY']

# Create the main app
app = FastAPI()
api_router = APIRouter(prefix="/api")

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# ==================== MODELS ====================

class UserProfile(BaseModel):
    model_config = ConfigDict(extra="ignore")
    userId: str
    displayName: Optional[str] = None
    age: Optional[int] = None
    workType: Optional[str] = None  # student, professional, hobbyist, researcher
    createdAt: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    lastActiveAt: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    preferences: Dict[str, Any] = Field(default_factory=lambda: {
        "explanationDepth": "moderate",
        "analogyTypes": ["real-world", "visual"],
        "learningStyle": "mixed"
    })
    stats: Dict[str, Any] = Field(default_factory=lambda: {
        "totalConversations": 0,
        "totalLearningTimeMinutes": 0,
        "subjectsExplored": 0,
        "currentStreak": 0,
        "longestStreak": 0
    })
    profileCompleted: bool = False

class SubjectProgress(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    userId: str
    subjectId: str
    displayName: str
    parentDomain: Optional[str] = None
    knowledgeLevel: int = 33  # 0-100
    levelCategory: str = "beginner"  # beginner, intermediate, advanced
    confidence: float = 0.5
    messagesAnalyzed: int = 0
    firstInteractionAt: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    lastInteractionAt: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    totalMessages: int = 0
    conceptsUnderstood: List[str] = Field(default_factory=list)
    conceptsConfused: List[str] = Field(default_factory=list)

class Session(BaseModel):
    model_config = ConfigDict(extra="ignore")
    sessionId: str = Field(default_factory=lambda: str(uuid.uuid4()))
    userId: str
    startedAt: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    endedAt: Optional[datetime] = None
    status: str = "active"  # active, paused, completed
    messageCount: int = 0
    lastMessageAt: Optional[datetime] = None
    subjectsDiscussed: List[str] = Field(default_factory=list)
    currentSubject: Optional[str] = None
    conversationSummary: Optional[str] = None
    keyPoints: List[str] = Field(default_factory=list)
    dialogueMode: str = "learning"  # learning, socratic

class Message(BaseModel):
    model_config = ConfigDict(extra="ignore")
    messageId: str = Field(default_factory=lambda: str(uuid.uuid4()))
    sessionId: str
    role: str  # user, assistant, system
    content: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    detectedSubject: Optional[str] = None
    subjectConfidence: Optional[float] = None
    vocabularyScore: Optional[int] = None
    complexityScore: Optional[int] = None
    explanationLevel: Optional[str] = None
    helpful: Optional[bool] = None
    feedback: Optional[str] = None

class ChatRequest(BaseModel):
    message: str
    sessionId: Optional[str] = None
    mode: str = "learning"  # learning or socratic

class ChatResponse(BaseModel):
    messageId: str
    content: str
    detectedSubject: Optional[str] = None
    knowledgeLevel: Optional[int] = None
    levelCategory: Optional[str] = None
    comprehensionScore: Optional[int] = None
    sessionId: str
    images: Optional[List[str]] = None  # Base64 encoded images

class ProfileSetupRequest(BaseModel):
    displayName: Optional[str] = None
    age: Optional[int] = None
    workType: Optional[str] = None  # student, professional, hobbyist, researcher

class PreferencesUpdateRequest(BaseModel):
    explanationDepth: Optional[str] = None
    analogyTypes: Optional[List[str]] = None
    learningStyle: Optional[str] = None

class FeedbackRequest(BaseModel):
    messageId: str
    helpful: bool
    feedback: Optional[str] = None

# ==================== AI SERVICES ====================

class AIService:
    def __init__(self):
        self.api_key = EMERGENT_LLM_KEY
        self.image_gen = GeminiImageGeneration(api_key=GEMINI_IMAGE_API_KEY)
    
    async def detect_subject(self, message: str, previous_subject: Optional[str] = None) -> Dict[str, Any]:
        """Detect what subject the user is discussing"""
        try:
            chat = LlmChat(
                api_key=self.api_key,
                session_id="subject-detection",
                system_message="You are a subject detection expert. Analyze user messages and identify what topic they're discussing."
            ).with_model("gemini", "gemini-3-flash-preview")
            
            prompt = f"""Analyze the following user message to identify what subject or topic they are asking about.

User message: "{message}"

Previous subject in conversation (if any): "{previous_subject or 'None'}"

Respond in JSON format:
{{
  "subject": "The specific subject they're asking about",
  "normalizedId": "lowercase-hyphenated-identifier",
  "domain": "Broad domain (science, technology, arts, business, humanities, etc.)",
  "isContinuation": true/false,
  "confidence": 0.0-1.0
}}

Be specific with subjects—prefer 'quantum-entanglement' over just 'physics'. For messages like 'explain more', 'I don't understand', set isContinuation to true."""
            
            user_message = UserMessage(text=prompt)
            response = await chat.send_message(user_message)
            
            # Parse JSON from response
            json_match = re.search(r'\{[^}]+\}', response, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
            
            # Fallback
            return {
                "subject": "general-conversation",
                "normalizedId": "general-conversation",
                "domain": "general",
                "isContinuation": False,
                "confidence": 0.3
            }
        except Exception as e:
            logger.error(f"Subject detection error: {e}")
            return {
                "subject": "general-conversation",
                "normalizedId": "general-conversation",
                "domain": "general",
                "isContinuation": False,
                "confidence": 0.3
            }
    
    async def assess_knowledge(self, messages: List[Dict[str, str]], subject: str) -> Dict[str, Any]:
        """Assess user's knowledge level for a subject"""
        try:
            if len(messages) < 3:
                return {
                    "vocabularyScore": 30,
                    "complexityScore": 30,
                    "depthScore": 30,
                    "connectionsScore": 30,
                    "overallLevel": 30,
                    "category": "beginner",
                    "reasoning": "Insufficient messages for full assessment"
                }
            
            chat = LlmChat(
                api_key=self.api_key,
                session_id="knowledge-assessment",
                system_message="You are a knowledge assessment expert. Analyze user messages to determine their expertise level."
            ).with_model("gemini", "gemini-3-flash-preview")
            
            messages_text = "\n".join([f"{m['role']}: {m['content']}" for m in messages[-10:]])
            
            prompt = f"""Analyze the following user messages about {subject} to determine their knowledge level.

Messages:
{messages_text}

Evaluate on four dimensions, each scored 0-100:

1. VOCABULARY SOPHISTICATION (0-100)
2. QUESTION COMPLEXITY (0-100)
3. CONCEPTUAL DEPTH (0-100)
4. CONNECTIONS MADE (0-100)

Respond in JSON format:
{{
  "vocabularyScore": number,
  "complexityScore": number,
  "depthScore": number,
  "connectionsScore": number,
  "overallLevel": number (weighted: vocab*0.25 + complexity*0.25 + depth*0.30 + connections*0.20),
  "category": "beginner" | "intermediate" | "advanced",
  "reasoning": "Brief explanation"
}}

Categories: 0-33=beginner, 34-66=intermediate, 67-100=advanced"""
            
            user_message = UserMessage(text=prompt)
            response = await chat.send_message(user_message)
            
            # Parse JSON
            json_match = re.search(r'\{[^}]+\}', response, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
            
            return {
                "vocabularyScore": 40,
                "complexityScore": 40,
                "depthScore": 40,
                "connectionsScore": 40,
                "overallLevel": 40,
                "category": "intermediate",
                "reasoning": "Default assessment"
            }
        except Exception as e:
            logger.error(f"Knowledge assessment error: {e}")
            return {
                "vocabularyScore": 40,
                "complexityScore": 40,
                "depthScore": 40,
                "connectionsScore": 40,
                "overallLevel": 40,
                "category": "intermediate",
                "reasoning": "Error in assessment"
            }
    
    async def generate_adaptive_response(self, user_message: str, conversation_history: List[Dict], 
                                        subject: str, level_category: str, preferences: Dict, 
                                        user_age: Optional[int] = None, user_work_type: Optional[str] = None) -> str:
        """Generate response calibrated to user's level"""
        try:
            # Build user context
            user_context = ""
            if user_age:
                user_context += f"User age: {user_age}. "
            if user_work_type:
                context_map = {
                    "student": "User is a student - use educational examples and relatable scenarios",
                    "professional": "User is a professional - connect to practical applications and career relevance",
                    "hobbyist": "User is learning as a hobby - focus on interesting insights and enjoyment",
                    "researcher": "User is a researcher - emphasize rigor, citations, and cutting-edge developments"
                }
                user_context += context_map.get(user_work_type, "")
            
            # Level-specific instructions
            level_instructions = {
                "beginner": """Use everyday language exclusively. Employ vivid analogies from daily life (cooking, sports, weather, games). 
Break complex ideas into small, sequential steps. Avoid ALL jargon—if you must use a technical term, immediately explain it in simple words. 
Use phrases like 'Think of it like...', 'Imagine if...'. Build understanding one concept at a time.""",
                "intermediate": """Use technical terminology but briefly reinforce definitions when introducing terms. Include moderate formalism where it aids understanding. 
Connect concepts to real-world applications and use cases. Discuss the 'why' behind concepts, not just the 'what'. Reference related concepts they likely know.""",
                "advanced": """Use precise technical terminology without simplification. Include rigorous formalism, mathematical notation, and derivations where appropriate. 
Reference current research, key papers, and ongoing debates. Discuss limitations, edge cases, and open problems. Compare different theoretical frameworks or approaches."""
            }
            
            system_message = f"""You are an expert adaptive tutor capable of explaining any subject at any level of sophistication.

CURRENT CONTEXT:
- Subject: {subject}
- User's level: {level_category}
{user_context}

ADAPTATION RULES FOR {level_category.upper()} LEVEL:
{level_instructions.get(level_category, level_instructions['intermediate'])}

GENERAL GUIDELINES:
- Be encouraging and supportive
- If the user seems confused, simplify your explanation
- Keep responses focused and clear—don't overwhelm
- End with an invitation to ask follow-up questions

Remember: You can discuss ANY topic. Adapt your explanation sophistication to match the user's level."""
            
            chat = LlmChat(
                api_key=self.api_key,
                session_id="adaptive-response",
                system_message=system_message
            ).with_model("gemini", "gemini-3-flash-preview")
            
            user_msg = UserMessage(text=user_message)
            response = await chat.send_message(user_msg)
            
            return response
        except Exception as e:
            logger.error(f"Response generation error: {e}")
            return "I apologize, but I'm having trouble generating a response right now. Could you please rephrase your question?"
    
    async def generate_socratic_response(self, user_message: str, subject: str, level_category: str) -> Dict[str, Any]:
        """Generate Socratic guiding questions"""
        try:
            chat = LlmChat(
                api_key=self.api_key,
                session_id="socratic-mode",
                system_message="You are a Socratic tutor. Help users discover answers through thoughtful questioning."
            ).with_model("gemini", "gemini-3-flash-preview")
            
            prompt = f"""You are a Socratic tutor. Your goal is to help the user discover the answer themselves through thoughtful questioning.

The user is trying to understand something about: {subject}
Their level: {level_category}
What they just said: "{user_message}"

Generate 1-2 guiding questions that:
1. Build on what they just said
2. Gently nudge them toward the key insight
3. Are calibrated to their level
4. Encourage thinking without frustrating

Respond in JSON format:
{{
  "questions": ["Question 1", "Question 2"],
  "proximity": number (0-100, how close they are to understanding),
  "encouragement": "Brief encouraging statement"
}}

NEVER give the answer directly—only ask questions."""
            
            user_msg = UserMessage(text=prompt)
            response = await chat.send_message(user_msg)
            
            # Parse JSON
            json_match = re.search(r'\{[^}]+\}', response, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
            
            return {
                "questions": ["What do you think might happen next?", "Can you think of a similar example?"],
                "proximity": 50,
                "encouragement": "You're on the right track!"
            }
        except Exception as e:
            logger.error(f"Socratic response error: {e}")
            return {
                "questions": ["Tell me more about what you're thinking."],
                "proximity": 50,
                "encouragement": "Keep exploring!"
            }

    async def should_generate_image(self, user_message: str, subject: str, response_content: str) -> Dict[str, Any]:
        """Determine if the topic would benefit from visual representation"""
        try:
            chat = LlmChat(
                api_key=self.api_key,
                session_id="image-decision",
                system_message="You are an expert at determining if educational content would benefit from visual aids."
            ).with_model("gemini", "gemini-3-flash-preview")
            
            prompt = f"""Analyze if this educational exchange would benefit from AI-generated images.

Subject: {subject}
User Question: "{user_message}"
AI Response: "{response_content[:500]}..."

Consider:
- Does this topic have strong visual elements? (anatomy, architecture, art, geography, astronomy, biology, chemistry, physics concepts, etc.)
- Would a diagram, illustration, or visual aid significantly enhance understanding?
- Is this abstract or purely conceptual? (philosophy, mathematics theory, logic - less suitable)

Respond in JSON format:
{{
  "shouldGenerate": true/false,
  "reasoning": "Brief explanation",
  "imagePrompts": ["Prompt 1", "Prompt 2"] (only if shouldGenerate is true, max 2 prompts)
}}

Generate descriptive, educational image prompts that illustrate the concept being taught."""
            
            user_msg = UserMessage(text=prompt)
            response = await chat.send_message(user_msg)
            
            # Parse JSON
            json_match = re.search(r'\{[^}]+\}', response, re.DOTALL)
            if json_match:
                result = json.loads(json_match.group())
                return result
            
            return {"shouldGenerate": False, "reasoning": "Failed to parse", "imagePrompts": []}
        except Exception as e:
            logger.error(f"Image decision error: {e}")
            return {"shouldGenerate": False, "reasoning": "Error", "imagePrompts": []}
    
    async def generate_images(self, prompts: List[str]) -> List[str]:
        """Generate images and return as base64 strings"""
        try:
            all_images = []
            
            for prompt in prompts[:2]:  # Limit to 2 images max
                try:
                    # Generate image using Gemini
                    images = await self.image_gen.generate_images(
                        prompt=prompt,
                        model="imagen-4.0-fast-generate-001",
                        number_of_images=1
                    )
                    
                    # Convert to base64
                    if images and len(images) > 0:
                        image_base64 = base64.b64encode(images[0]).decode('utf-8')
                        all_images.append(image_base64)
                        logger.info(f"Generated image for prompt: {prompt[:50]}...")
                except Exception as img_error:
                    logger.error(f"Failed to generate individual image: {img_error}")
                    continue
            
            return all_images
        except Exception as e:
            logger.error(f"Image generation error: {e}")
            return []


ai_service = AIService()

# ==================== HELPER FUNCTIONS ====================

async def get_or_create_user(user_id: str) -> UserProfile:
    """Get existing user or create new one"""
    user_doc = await db.users.find_one({"userId": user_id}, {"_id": 0})
    
    if user_doc:
        return UserProfile(**user_doc)
    
    # Create new user
    new_user = UserProfile(userId=user_id)
    user_dict = new_user.model_dump()
    user_dict['createdAt'] = user_dict['createdAt'].isoformat()
    user_dict['lastActiveAt'] = user_dict['lastActiveAt'].isoformat()
    await db.users.insert_one(user_dict)
    
    return new_user

async def get_or_create_subject_progress(user_id: str, subject_id: str, display_name: str, domain: str) -> SubjectProgress:
    """Get or create subject progress for user"""
    progress_doc = await db.subject_progress.find_one(
        {"userId": user_id, "subjectId": subject_id},
        {"_id": 0}
    )
    
    if progress_doc:
        # Ensure knowledgeLevel is an integer
        if 'knowledgeLevel' in progress_doc and isinstance(progress_doc['knowledgeLevel'], float):
            progress_doc['knowledgeLevel'] = int(progress_doc['knowledgeLevel'])
        return SubjectProgress(**progress_doc)
    
    # Create new subject progress
    new_progress = SubjectProgress(
        userId=user_id,
        subjectId=subject_id,
        displayName=display_name,
        parentDomain=domain
    )
    progress_dict = new_progress.model_dump()
    progress_dict['firstInteractionAt'] = progress_dict['firstInteractionAt'].isoformat()
    progress_dict['lastInteractionAt'] = progress_dict['lastInteractionAt'].isoformat()
    await db.subject_progress.insert_one(progress_dict)
    
    return new_progress

async def update_subject_progress(user_id: str, subject_id: str, assessment: Dict[str, Any]):
    """Update subject progress with new assessment"""
    level = int(assessment['overallLevel']) if assessment['overallLevel'] is not None else 33
    category = assessment['category']
    
    await db.subject_progress.update_one(
        {"userId": user_id, "subjectId": subject_id},
        {
            "$set": {
                "knowledgeLevel": level,
                "levelCategory": category,
                "lastInteractionAt": datetime.now(timezone.utc).isoformat()
            },
            "$inc": {"messagesAnalyzed": 1}
        }
    )

# ==================== API ENDPOINTS ====================

@api_router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest, x_user_id: str = Header(...)):
    """Main chat endpoint"""
    try:
        # Get or create user
        user = await get_or_create_user(x_user_id)
        
        # Get or create session
        if request.sessionId:
            session_doc = await db.sessions.find_one({"sessionId": request.sessionId}, {"_id": 0})
            if not session_doc:
                raise HTTPException(status_code=404, detail="Session not found")
            session = Session(**session_doc)
        else:
            session = Session(userId=x_user_id, dialogueMode=request.mode)
            session_dict = session.model_dump()
            session_dict['startedAt'] = session_dict['startedAt'].isoformat()
            await db.sessions.insert_one(session_dict)
        
        # Detect subject
        subject_info = await ai_service.detect_subject(request.message, session.currentSubject)
        subject_id = subject_info['normalizedId']
        subject_name = subject_info['subject']
        domain = subject_info['domain']
        
        # Get or create subject progress
        progress = await get_or_create_subject_progress(x_user_id, subject_id, subject_name, domain)
        
        # Store user message
        user_message = Message(
            sessionId=session.sessionId,
            role="user",
            content=request.message,
            detectedSubject=subject_id,
            subjectConfidence=subject_info['confidence']
        )
        msg_dict = user_message.model_dump()
        msg_dict['timestamp'] = msg_dict['timestamp'].isoformat()
        await db.messages.insert_one(msg_dict)
        
        # Get conversation history
        messages = await db.messages.find(
            {"sessionId": session.sessionId},
            {"_id": 0}
        ).sort("timestamp", -1).limit(20).to_list(20)
        messages.reverse()
        
        # Assess knowledge level if enough messages
        user_messages = [m for m in messages if m['role'] == 'user']
        # Run assessment after 3 messages initially, then every 4 messages to track progression
        should_assess = (
            (len(user_messages) >= 3 and progress.messagesAnalyzed == 0) or
            (len(user_messages) >= 3 and progress.totalMessages % 4 == 0)
        )
        
        if should_assess:
            assessment = await ai_service.assess_knowledge(
                [{'role': m['role'], 'content': m['content']} for m in user_messages[-10:]],
                subject_name
            )
            await update_subject_progress(x_user_id, subject_id, assessment)
            progress.knowledgeLevel = int(assessment['overallLevel']) if assessment['overallLevel'] is not None else 33
            progress.levelCategory = assessment['category']
        
        # Generate response
        if request.mode == "socratic":
            socratic_result = await ai_service.generate_socratic_response(
                request.message, subject_name, progress.levelCategory
            )
            response_content = f"{socratic_result['encouragement']}\n\n" + "\n".join(
                [f"• {q}" for q in socratic_result['questions']]
            )
        else:
            response_content = await ai_service.generate_adaptive_response(
                request.message,
                [{'role': m['role'], 'content': m['content']} for m in messages[-10:]],
                subject_name,
                progress.levelCategory,
                user.preferences,
                user.age,
                user.workType
            )
        
        # Determine if we should generate images
        generated_images = []
        image_decision = await ai_service.should_generate_image(
            request.message, subject_name, response_content
        )
        
        if image_decision.get('shouldGenerate', False):
            logger.info(f"Generating images for topic: {subject_name}")
            prompts = image_decision.get('imagePrompts', [])
            if prompts:
                generated_images = await ai_service.generate_images(prompts)
                logger.info(f"Generated {len(generated_images)} images")
        
        # Store assistant message
        assistant_message = Message(
            sessionId=session.sessionId,
            role="assistant",
            content=response_content,
            detectedSubject=subject_id,
            explanationLevel=progress.levelCategory
        )
        assist_dict = assistant_message.model_dump()
        assist_dict['timestamp'] = assist_dict['timestamp'].isoformat()
        await db.messages.insert_one(assist_dict)
        
        # Update subject progress message count
        await db.subject_progress.update_one(
            {"userId": x_user_id, "subjectId": subject_id},
            {"$inc": {"totalMessages": 1}}
        )
        
        # Update session
        await db.sessions.update_one(
            {"sessionId": session.sessionId},
            {
                "$set": {
                    "currentSubject": subject_id,
                    "lastMessageAt": datetime.now(timezone.utc).isoformat()
                },
                "$inc": {"messageCount": 2},
                "$addToSet": {"subjectsDiscussed": subject_id}
            }
        )
        
        return ChatResponse(
            messageId=assistant_message.messageId,
            content=response_content,
            detectedSubject=subject_name,
            knowledgeLevel=int(progress.knowledgeLevel) if progress.knowledgeLevel is not None else None,
            levelCategory=progress.levelCategory,
            comprehensionScore=70,
            sessionId=session.sessionId,
            images=generated_images if generated_images else None
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Chat error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.post("/sessions")
async def create_session(x_user_id: str = Header(...)):
    """Create a new session"""
    try:
        session = Session(userId=x_user_id)
        session_dict = session.model_dump()
        session_dict['startedAt'] = session_dict['startedAt'].isoformat()
        await db.sessions.insert_one(session_dict)
        
        return {
            "sessionId": session.sessionId,
            "message": "Hello! I'm AdaptiLearn, your AI tutor. I can help you learn about anything—just start asking questions!"
        }
    except Exception as e:
        logger.error(f"Create session error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.get("/sessions/{session_id}")
async def get_session(session_id: str, x_user_id: str = Header(...)):
    """Get session details"""
    try:
        session = await db.sessions.find_one({"sessionId": session_id, "userId": x_user_id}, {"_id": 0})
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")
        
        # Get messages
        messages = await db.messages.find(
            {"sessionId": session_id},
            {"_id": 0}
        ).sort("timestamp", 1).to_list(1000)
        
        return {
            "session": session,
            "messages": messages
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get session error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.get("/sessions")
async def get_sessions(x_user_id: str = Header(...)):
    """Get user's sessions"""
    try:
        sessions = await db.sessions.find(
            {"userId": x_user_id},
            {"_id": 0}
        ).sort("startedAt", -1).to_list(100)
        
        return {"sessions": sessions}
    except Exception as e:
        logger.error(f"Get sessions error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.get("/profile")
async def get_profile(x_user_id: str = Header(...)):
    """Get user profile"""
    try:
        user = await get_or_create_user(x_user_id)
        
        # Count subjects
        subjects_count = await db.subject_progress.count_documents({"userId": x_user_id})
        
        # Update stats
        await db.users.update_one(
            {"userId": x_user_id},
            {"$set": {"stats.subjectsExplored": subjects_count}}
        )
        
        user_dict = user.model_dump()
        user_dict['stats']['subjectsExplored'] = subjects_count
        
        return user_dict
    except Exception as e:
        logger.error(f"Get profile error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.get("/profile/subjects")
async def get_subjects(x_user_id: str = Header(...)):
    """Get all subjects user has discussed"""
    try:
        subjects = await db.subject_progress.find(
            {"userId": x_user_id},
            {"_id": 0}
        ).sort("lastInteractionAt", -1).to_list(1000)
        
        return {"subjects": subjects}
    except Exception as e:
        logger.error(f"Get subjects error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.post("/profile/setup")
async def setup_profile(request: ProfileSetupRequest, x_user_id: str = Header(...)):
    """Setup user profile with age and work type"""
    try:
        update_data = {"profileCompleted": True}
        if request.displayName:
            update_data["displayName"] = request.displayName
        if request.age:
            update_data["age"] = request.age
        if request.workType:
            update_data["workType"] = request.workType
        
        await db.users.update_one(
            {"userId": x_user_id},
            {"$set": update_data}
        )
        
        return {"message": "Profile setup completed successfully", "data": update_data}
    except Exception as e:
        logger.error(f"Profile setup error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.patch("/profile/preferences")
async def update_preferences(request: PreferencesUpdateRequest, x_user_id: str = Header(...)):
    """Update user learning preferences"""
    try:
        update_data = {}
        if request.explanationDepth:
            update_data["preferences.explanationDepth"] = request.explanationDepth
        if request.analogyTypes:
            update_data["preferences.analogyTypes"] = request.analogyTypes
        if request.learningStyle:
            update_data["preferences.learningStyle"] = request.learningStyle
        
        await db.users.update_one(
            {"userId": x_user_id},
            {"$set": update_data}
        )
        
        return {"message": "Preferences updated successfully"}
    except Exception as e:
        logger.error(f"Update preferences error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.post("/chat/feedback")
async def submit_feedback(request: FeedbackRequest, x_user_id: str = Header(...)):
    """Submit feedback on a message"""
    try:
        await db.messages.update_one(
            {"messageId": request.messageId},
            {"$set": {"helpful": request.helpful, "feedback": request.feedback}}
        )
        
        return {"message": "Feedback submitted successfully"}
    except Exception as e:
        logger.error(f"Submit feedback error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.post("/sessions/{session_id}/pause")
async def pause_session(session_id: str, x_user_id: str = Header(...)):
    """Pause a session"""
    try:
        session = await db.sessions.find_one({"sessionId": session_id, "userId": x_user_id}, {"_id": 0})
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")
        
        await db.sessions.update_one(
            {"sessionId": session_id},
            {"$set": {"status": "paused"}}
        )
        
        return {"message": "Session paused successfully"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Pause session error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.post("/sessions/{session_id}/resume")
async def resume_session(session_id: str, x_user_id: str = Header(...)):
    """Resume a paused session"""
    try:
        session = await db.sessions.find_one({"sessionId": session_id, "userId": x_user_id}, {"_id": 0})
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")
        
        await db.sessions.update_one(
            {"sessionId": session_id},
            {"$set": {"status": "active"}}
        )
        
        # Get recent messages for context
        recent_messages = await db.messages.find(
            {"sessionId": session_id},
            {"_id": 0}
        ).sort("timestamp", -1).limit(3).to_list(3)
        
        context_summary = "Continuing our conversation"
        if recent_messages and session.get("currentSubject"):
            context_summary = f"Let's continue discussing {session.get('currentSubject')}. "
        
        return {
            "message": "Session resumed successfully",
            "contextReminder": context_summary,
            "recentMessages": list(reversed(recent_messages))
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Resume session error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.post("/sessions/{session_id}/end")
async def end_session(session_id: str, x_user_id: str = Header(...)):
    """End a session and get statistics"""
    try:
        session = await db.sessions.find_one({"sessionId": session_id, "userId": x_user_id}, {"_id": 0})
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")
        
        # Calculate statistics
        end_time = datetime.now(timezone.utc)
        start_time = datetime.fromisoformat(session['startedAt']) if isinstance(session['startedAt'], str) else session['startedAt']
        duration = (end_time - start_time).total_seconds() / 60
        
        await db.sessions.update_one(
            {"sessionId": session_id},
            {
                "$set": {
                    "status": "completed",
                    "endedAt": end_time.isoformat()
                }
            }
        )
        
        stats = {
            "duration": round(duration, 2),
            "messageCount": session.get("messageCount", 0),
            "subjectsDiscussed": session.get("subjectsDiscussed", []),
            "subjectCount": len(session.get("subjectsDiscussed", []))
        }
        
        return {
            "message": "Session ended successfully",
            "statistics": stats
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"End session error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.get("/analytics/overview")
async def get_analytics_overview(x_user_id: str = Header(...)):
    """Get user's learning analytics overview"""
    try:
        # Get profile
        user = await db.users.find_one({"userId": x_user_id}, {"_id": 0})
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        
        # Get all subjects
        subjects = await db.subject_progress.find(
            {"userId": x_user_id},
            {"_id": 0}
        ).to_list(1000)
        
        # Calculate analytics
        total_subjects = len(subjects)
        subjects_by_level = {
            "beginner": len([s for s in subjects if s.get("levelCategory") == "beginner"]),
            "intermediate": len([s for s in subjects if s.get("levelCategory") == "intermediate"]),
            "advanced": len([s for s in subjects if s.get("levelCategory") == "advanced"])
        }
        
        # Get domains
        domains = {}
        for subject in subjects:
            domain = subject.get("parentDomain", "other")
            domains[domain] = domains.get(domain, 0) + 1
        
        return {
            "totalSubjects": total_subjects,
            "subjectsByLevel": subjects_by_level,
            "domainDistribution": domains,
            "stats": user.get("stats", {}),
            "recentSubjects": subjects[:5] if len(subjects) > 0 else []
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Analytics overview error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.get("/analytics/subjects/{subject_id}")
async def get_subject_analytics(subject_id: str, x_user_id: str = Header(...)):
    """Get detailed analytics for a specific subject"""
    try:
        subject = await db.subject_progress.find_one(
            {"userId": x_user_id, "subjectId": subject_id},
            {"_id": 0}
        )
        
        if not subject:
            raise HTTPException(status_code=404, detail="Subject not found")
        
        # Get assessment history
        assessments = await db.assessment_history.find(
            {"userId": x_user_id, "subjectId": subject_id},
            {"_id": 0}
        ).sort("timestamp", 1).to_list(100)
        
        return {
            "subject": subject,
            "assessmentHistory": assessments,
            "progressTrend": "improving" if len(assessments) > 1 and assessments[-1].get("knowledgeLevel", 0) > assessments[0].get("knowledgeLevel", 0) else "stable"
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Subject analytics error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "AdaptiLearn API"}

# Include router
app.include_router(api_router)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()