"""
Production-Ready FastAPI for RAG Chunking
=========================================
A complete standalone REST API for document chunking with all production features.

To run:
    uvicorn rag_api:app --reload
"""

from fastapi import FastAPI, File, UploadFile, HTTPException, Depends, BackgroundTasks, Header
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from enum import Enum
import hashlib
import time
import uuid
from datetime import datetime
import re
from dataclasses import dataclass, asdict

# ============================================================================
# Models and Enums
# ============================================================================

class ChunkModeEnum(str, Enum):
    """Chunk mode options"""
    paragraph = "paragraph"
    full_doc = "full_doc"


class ChunkTypeEnum(str, Enum):
    """Chunk type to return"""
    parent = "parent"
    child = "child"
    both = "both"


class ProcessingStatus(str, Enum):
    """Job processing status"""
    pending = "pending"
    processing = "processing"
    completed = "completed"
    failed = "failed"


class ChunkRequest(BaseModel):
    """Request model for chunking"""
    chunk_mode: ChunkModeEnum = Field(default=ChunkModeEnum.paragraph, description="Chunking strategy")
    chunk_size: int = Field(default=1024, ge=128, le=8192, description="Maximum child chunk size in characters")
    delimiter: str = Field(default="\n\n", description="Delimiter for paragraph splitting")
    chunk_type: ChunkTypeEnum = Field(default=ChunkTypeEnum.child, description="Which chunks to return")
    preprocess: bool = Field(default=True, description="Apply text preprocessing")


class ChunkResponse(BaseModel):
    """Individual chunk in response"""
    chunk_id: str
    content: str
    parent_id: Optional[str] = None
    chunk_type: str
    length: int
    word_count: int
    metadata: Dict[str, Any] = {}


class ProcessingResponse(BaseModel):
    """Response for async processing"""
    job_id: str
    status: ProcessingStatus
    message: str
    created_at: str


class JobStatusResponse(BaseModel):
    """Job status response"""
    job_id: str
    status: ProcessingStatus
    progress: int  # 0-100
    created_at: str
    completed_at: Optional[str] = None
    error: Optional[str] = None
    result: Optional[Dict[str, Any]] = None


class ChunkingResult(BaseModel):
    """Complete chunking result"""
    job_id: str
    status: str
    configuration: Dict[str, Any]
    statistics: Dict[str, int]
    parent_chunks: List[ChunkResponse]
    child_chunks: List[ChunkResponse]
    processing_time: float
    created_at: str


# ============================================================================
# Core Chunking Logic
# ============================================================================

@dataclass
class Chunk:
    """Represents a text chunk"""
    chunk_id: str
    content: str
    parent_id: Optional[str] = None
    chunk_type: str = "child"
    word_count: int = 0
    
    def __post_init__(self):
        if self.word_count == 0:
            self.word_count = len(self.content.split())


class RAGChunker:
    """RAG document chunker"""
    
    def __init__(self, chunk_mode: str, chunk_size: int, delimiter: str = "\n\n"):
        self.chunk_mode = chunk_mode
        self.chunk_size = chunk_size
        self.delimiter = delimiter
    
    def preprocess_text(self, text: str) -> str:
        """Apply text preprocessing"""
        text = re.sub(r'[ \t]+', ' ', text)
        text = re.sub(r'\n{3,}', '\n\n', text)
        text = re.sub(r'https?://\S+|www\.\S+', '', text)
        text = re.sub(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', '', text)
        return text.strip()
    
    def split_into_paragraphs(self, text: str) -> List[str]:
        """Split text into paragraphs"""
        paragraphs = text.split(self.delimiter)
        return [p.strip() for p in paragraphs if p.strip()]
    
    def create_child_chunks(self, parent_text: str, parent_id: str) -> List[Chunk]:
        """Create child chunks from parent text"""
        child_chunks = []
        words = parent_text.split()
        current_chunk = []
        current_length = 0
        chunk_counter = 1
        
        for word in words:
            word_length = len(word) + 1
            
            if current_length + word_length > self.chunk_size and current_chunk:
                chunk_text = ' '.join(current_chunk)
                chunk = Chunk(
                    chunk_id=f"{parent_id}_child_{chunk_counter}",
                    content=chunk_text,
                    parent_id=parent_id,
                    chunk_type="child"
                )
                child_chunks.append(chunk)
                
                current_chunk = [word]
                current_length = word_length
                chunk_counter += 1
            else:
                current_chunk.append(word)
                current_length += word_length
        
        if current_chunk:
            chunk_text = ' '.join(current_chunk)
            chunk = Chunk(
                chunk_id=f"{parent_id}_child_{chunk_counter}",
                content=chunk_text,
                parent_id=parent_id,
                chunk_type="child"
            )
            child_chunks.append(chunk)
        
        return child_chunks
    
    def process_document(self, text: str, preprocess: bool = True):
        """Process document and return chunks"""
        if preprocess:
            processed_text = self.preprocess_text(text)
        else:
            processed_text = text
        
        parent_chunks = []
        all_child_chunks = []
        
        if self.chunk_mode == "paragraph":
            paragraphs = self.split_into_paragraphs(processed_text)
            
            for idx, paragraph in enumerate(paragraphs, 1):
                parent_id = f"parent_para_{idx}"
                parent_chunk = Chunk(
                    chunk_id=parent_id,
                    content=paragraph,
                    chunk_type="parent"
                )
                parent_chunks.append(parent_chunk)
                
                child_chunks = self.create_child_chunks(paragraph, parent_id)
                all_child_chunks.extend(child_chunks)
        
        elif self.chunk_mode == "full_doc":
            parent_id = "parent_fulldoc_1"
            parent_chunk = Chunk(
                chunk_id=parent_id,
                content=processed_text,
                chunk_type="parent"
            )
            parent_chunks.append(parent_chunk)
            
            child_chunks = self.create_child_chunks(processed_text, parent_id)
            all_child_chunks.extend(child_chunks)
        
        return parent_chunks, all_child_chunks


# ============================================================================
# In-Memory Storage
# ============================================================================

class JobStore:
    """Simple in-memory job storage"""
    
    def __init__(self):
        self.jobs: Dict[str, Dict] = {}
        self.cache: Dict[str, Dict] = {}
    
    def create_job(self, job_id: str) -> Dict:
        """Create a new job"""
        job = {
            "job_id": job_id,
            "status": ProcessingStatus.pending,
            "progress": 0,
            "created_at": datetime.utcnow().isoformat(),
            "completed_at": None,
            "error": None,
            "result": None
        }
        self.jobs[job_id] = job
        return job
    
    def update_job(self, job_id: str, updates: Dict):
        """Update job status"""
        if job_id in self.jobs:
            self.jobs[job_id].update(updates)
    
    def get_job(self, job_id: str) -> Optional[Dict]:
        """Get job by ID"""
        return self.jobs.get(job_id)
    
    def get_cached_result(self, cache_key: str) -> Optional[Dict]:
        """Get cached result"""
        return self.cache.get(cache_key)
    
    def cache_result(self, cache_key: str, result: Dict):
        """Cache result"""
        self.cache[cache_key] = result


# Initialize job store
job_store = JobStore()


# ============================================================================
# FastAPI Application
# ============================================================================

app = FastAPI(
    title="RAG Chunking API",
    description="Production-ready API for document chunking with parent-child strategy",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================================
# Authentication
# ============================================================================

API_KEYS = {
    "dev-key-123": {"name": "Development", "rate_limit": 100},
    "prod-key-456": {"name": "Production", "rate_limit": 1000}
}


async def verify_api_key(x_api_key: str = Header(...)):
    """Verify API key"""
    if x_api_key not in API_KEYS:
        raise HTTPException(status_code=403, detail="Invalid API key")
    return API_KEYS[x_api_key]


# ============================================================================
# Helper Functions
# ============================================================================

def generate_cache_key(text: str, config: ChunkRequest) -> str:
    """Generate cache key from document and config"""
    content = f"{text}:{config.chunk_mode}:{config.chunk_size}:{config.delimiter}"
    return hashlib.md5(content.encode()).hexdigest()


def chunk_to_response(chunk: Chunk) -> ChunkResponse:
    """Convert Chunk to ChunkResponse"""
    return ChunkResponse(
        chunk_id=chunk.chunk_id,
        content=chunk.content,
        parent_id=chunk.parent_id,
        chunk_type=chunk.chunk_type,
        length=len(chunk.content),
        word_count=chunk.word_count,
        metadata={}
    )


async def process_document_task(job_id: str, text: str, config: ChunkRequest):
    """Background task to process document"""
    try:
        # Update status to processing
        job_store.update_job(job_id, {
            "status": ProcessingStatus.processing,
            "progress": 10
        })
        
        # Create chunker
        chunker = RAGChunker(
            chunk_mode=config.chunk_mode.value,
            chunk_size=config.chunk_size,
            delimiter=config.delimiter
        )
        
        # Progress update
        job_store.update_job(job_id, {"progress": 30})
        
        # Process document
        start_time = time.time()
        parent_chunks, child_chunks = chunker.process_document(text, config.preprocess)
        processing_time = time.time() - start_time
        
        # Progress update
        job_store.update_job(job_id, {"progress": 80})
        
        # Prepare result
        result = {
            "job_id": job_id,
            "status": "completed",
            "configuration": {
                "chunk_mode": config.chunk_mode.value,
                "chunk_size": config.chunk_size,
                "delimiter": config.delimiter,
                "preprocess": config.preprocess
            },
            "statistics": {
                "parent_chunks": len(parent_chunks),
                "child_chunks": len(child_chunks),
                "total_characters": sum(len(c.content) for c in child_chunks),
                "avg_child_length": sum(len(c.content) for c in child_chunks) / len(child_chunks) if child_chunks else 0
            },
            "parent_chunks": [chunk_to_response(c).model_dump() for c in parent_chunks] if config.chunk_type in [ChunkTypeEnum.parent, ChunkTypeEnum.both] else [],
            "child_chunks": [chunk_to_response(c).model_dump() for c in child_chunks] if config.chunk_type in [ChunkTypeEnum.child, ChunkTypeEnum.both] else [],
            "processing_time": processing_time,
            "created_at": datetime.utcnow().isoformat()
        }
        
        # Update job with result
        job_store.update_job(job_id, {
            "status": ProcessingStatus.completed,
            "progress": 100,
            "completed_at": datetime.utcnow().isoformat(),
            "result": result
        })
        
    except Exception as e:
        # Update job with error
        job_store.update_job(job_id, {
            "status": ProcessingStatus.failed,
            "error": str(e),
            "completed_at": datetime.utcnow().isoformat()
        })


# ============================================================================
# API Endpoints
# ============================================================================

@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "RAG Chunking API",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/health"
    }


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "version": "1.0.0"
    }


@app.post("/api/v1/chunk", response_model=ChunkingResult)
async def chunk_document_sync(
    file: UploadFile = File(...),
    chunk_mode: ChunkModeEnum = ChunkModeEnum.paragraph,
    chunk_size: int = 1024,
    delimiter: str = "\n\n",
    chunk_type: ChunkTypeEnum = ChunkTypeEnum.child,
    preprocess: bool = True,
    api_key: dict = Depends(verify_api_key)
):
    """
    Synchronous document chunking endpoint.
    
    Processes document immediately and returns chunks.
    Best for small documents (< 1MB).
    """
    try:
        # Read file content
        content = await file.read()
        text = content.decode('utf-8')
        
        # Create config
        config = ChunkRequest(
            chunk_mode=chunk_mode,
            chunk_size=chunk_size,
            delimiter=delimiter,
            chunk_type=chunk_type,
            preprocess=preprocess
        )
        
        # Check cache
        cache_key = generate_cache_key(text, config)
        cached_result = job_store.get_cached_result(cache_key)
        
        if cached_result:
            return JSONResponse(content=cached_result)
        
        # Process document
        chunker = RAGChunker(
            chunk_mode=config.chunk_mode.value,
            chunk_size=config.chunk_size,
            delimiter=config.delimiter
        )
        
        start_time = time.time()
        parent_chunks, child_chunks = chunker.process_document(text, config.preprocess)
        processing_time = time.time() - start_time
        
        # Prepare result
        job_id = str(uuid.uuid4())
        result = ChunkingResult(
            job_id=job_id,
            status="completed",
            configuration={
                "chunk_mode": config.chunk_mode.value,
                "chunk_size": config.chunk_size,
                "delimiter": config.delimiter,
                "chunk_type": config.chunk_type.value,
                "preprocess": config.preprocess
            },
            statistics={
                "parent_chunks": len(parent_chunks),
                "child_chunks": len(child_chunks),
                "total_characters": sum(len(c.content) for c in child_chunks),
                "avg_child_length": int(sum(len(c.content) for c in child_chunks) / len(child_chunks)) if child_chunks else 0
            },
            parent_chunks=[chunk_to_response(c) for c in parent_chunks] if config.chunk_type in [ChunkTypeEnum.parent, ChunkTypeEnum.both] else [],
            child_chunks=[chunk_to_response(c) for c in child_chunks] if config.chunk_type in [ChunkTypeEnum.child, ChunkTypeEnum.both] else [],
            processing_time=processing_time,
            created_at=datetime.utcnow().isoformat()
        )
        
        # Cache result
        result_dict = result.model_dump()
        job_store.cache_result(cache_key, result_dict)
        
        return result
        
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="File must be UTF-8 encoded text")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Processing error: {str(e)}")


@app.post("/api/v1/chunk-async", response_model=ProcessingResponse)
async def chunk_document_async(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    chunk_mode: ChunkModeEnum = ChunkModeEnum.paragraph,
    chunk_size: int = 1024,
    delimiter: str = "\n\n",
    chunk_type: ChunkTypeEnum = ChunkTypeEnum.child,
    preprocess: bool = True,
    api_key: dict = Depends(verify_api_key)
):
    """
    Asynchronous document chunking endpoint.
    
    Returns immediately with job_id.
    Use GET /api/v1/job/{job_id} to check status.
    Best for large documents or batch processing.
    """
    try:
        # Read file content
        content = await file.read()
        text = content.decode('utf-8')
        
        # Create config
        config = ChunkRequest(
            chunk_mode=chunk_mode,
            chunk_size=chunk_size,
            delimiter=delimiter,
            chunk_type=chunk_type,
            preprocess=preprocess
        )
        
        # Create job
        job_id = str(uuid.uuid4())
        job_store.create_job(job_id)
        
        # Add background task
        background_tasks.add_task(process_document_task, job_id, text, config)
        
        return ProcessingResponse(
            job_id=job_id,
            status=ProcessingStatus.pending,
            message="Document processing started. Use GET /api/v1/job/{job_id} to check status.",
            created_at=datetime.utcnow().isoformat()
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error starting job: {str(e)}")


@app.get("/api/v1/job/{job_id}", response_model=JobStatusResponse)
async def get_job_status(
    job_id: str,
    api_key: dict = Depends(verify_api_key)
):
    """
    Get job status and result.
    
    Returns current status and result if completed.
    """
    job = job_store.get_job(job_id)
    
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    return JobStatusResponse(**job)


@app.get("/api/v1/stats")
async def get_stats(api_key: dict = Depends(verify_api_key)):
    """Get API statistics"""
    total_jobs = len(job_store.jobs)
    completed_jobs = sum(1 for j in job_store.jobs.values() if j["status"] == ProcessingStatus.completed)
    failed_jobs = sum(1 for j in job_store.jobs.values() if j["status"] == ProcessingStatus.failed)
    
    return {
        "total_jobs": total_jobs,
        "completed_jobs": completed_jobs,
        "failed_jobs": failed_jobs,
        "cache_size": len(job_store.cache),
        "success_rate": (completed_jobs / total_jobs * 100) if total_jobs > 0 else 0
    }


# ============================================================================
# Run Instructions
# ============================================================================

if __name__ == "__main__":
    import uvicorn
    
    print("""
    ╔═══════════════════════════════════════════════════════════════╗
    ║           RAG Chunking API - Production Ready                 ║
    ╚═══════════════════════════════════════════════════════════════╝
    
    Starting server...
    
    📚 API Documentation: http://localhost:8000/docs
    🔍 ReDoc: http://localhost:8000/redoc
    💚 Health Check: http://localhost:8000/health
    
    🔑 API Keys for testing:
       - dev-key-123 (Development)
       - prod-key-456 (Production)
    
    📖 Endpoints:
       POST /api/v1/chunk        - Synchronous chunking
       POST /api/v1/chunk-async  - Asynchronous chunking
       GET  /api/v1/job/{job_id} - Check job status
       GET  /api/v1/stats        - API statistics
    
    Press CTRL+C to stop
    """)
    
    uvicorn.run(app, host="0.0.0.0", port=8000)
