# API Client Examples

## Overview

This document shows how to use the RAG Chunking API from different programming languages and platforms.

---

## 🔑 Authentication

All API requests require an API key in the header:

```
X-API-Key: your-api-key-here
```

**Test API Keys:**
- `dev-key-123` - Development (100 req/hour)
- `prod-key-456` - Production (1000 req/hour)

---

## 📡 Endpoints

### Base URL
```
http://localhost:8000
```

### Available Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Health check |
| POST | `/api/v1/chunk` | Synchronous chunking |
| POST | `/api/v1/chunk-async` | Asynchronous chunking |
| GET | `/api/v1/job/{job_id}` | Get job status |
| GET | `/api/v1/stats` | API statistics |

---

## Python Examples

### Example 1: Synchronous Chunking

```python
import requests

# Configuration
API_URL = "http://localhost:8000"
API_KEY = "dev-key-123"

# Headers
headers = {
    "X-API-Key": API_KEY
}

# Upload file
with open("document.txt", "rb") as f:
    files = {"file": ("document.txt", f, "text/plain")}
    
    params = {
        "chunk_mode": "paragraph",
        "chunk_size": 1024,
        "chunk_type": "child",
        "preprocess": True
    }
    
    response = requests.post(
        f"{API_URL}/api/v1/chunk",
        headers=headers,
        files=files,
        params=params
    )

# Get results
if response.status_code == 200:
    result = response.json()
    print(f"Job ID: {result['job_id']}")
    print(f"Parent Chunks: {result['statistics']['parent_chunks']}")
    print(f"Child Chunks: {result['statistics']['child_chunks']}")
    print(f"Processing Time: {result['processing_time']:.2f}s")
    
    # Access chunks
    for i, chunk in enumerate(result['child_chunks'][:5], 1):
        print(f"\nChunk {i}:")
        print(f"  ID: {chunk['chunk_id']}")
        print(f"  Length: {chunk['length']} chars")
        print(f"  Preview: {chunk['content'][:100]}...")
else:
    print(f"Error: {response.status_code} - {response.text}")
```

### Example 2: Asynchronous Chunking

```python
import requests
import time

API_URL = "http://localhost:8000"
API_KEY = "dev-key-123"

headers = {"X-API-Key": API_KEY}

# Start async job
with open("large_document.txt", "rb") as f:
    files = {"file": f}
    params = {"chunk_mode": "paragraph", "chunk_size": 1024}
    
    response = requests.post(
        f"{API_URL}/api/v1/chunk-async",
        headers=headers,
        files=files,
        params=params
    )
    
    job_data = response.json()
    job_id = job_data["job_id"]
    print(f"Job started: {job_id}")

# Poll for completion
while True:
    response = requests.get(
        f"{API_URL}/api/v1/job/{job_id}",
        headers=headers
    )
    
    status = response.json()
    print(f"Status: {status['status']} - Progress: {status['progress']}%")
    
    if status["status"] == "completed":
        result = status["result"]
        print(f"\n✅ Processing complete!")
        print(f"Child chunks: {len(result['child_chunks'])}")
        break
    elif status["status"] == "failed":
        print(f"❌ Job failed: {status['error']}")
        break
    
    time.sleep(1)
```

### Example 3: Batch Processing

```python
import requests
from concurrent.futures import ThreadPoolExecutor
import os

API_URL = "http://localhost:8000"
API_KEY = "dev-key-123"

def process_document(file_path):
    """Process a single document"""
    headers = {"X-API-Key": API_KEY}
    
    with open(file_path, "rb") as f:
        files = {"file": f}
        params = {"chunk_mode": "paragraph", "chunk_size": 1024}
        
        response = requests.post(
            f"{API_URL}/api/v1/chunk",
            headers=headers,
            files=files,
            params=params
        )
        
        if response.status_code == 200:
            result = response.json()
            return {
                "file": file_path,
                "success": True,
                "chunks": len(result["child_chunks"])
            }
        else:
            return {
                "file": file_path,
                "success": False,
                "error": response.text
            }

# Process multiple documents in parallel
documents = ["doc1.txt", "doc2.txt", "doc3.txt"]

with ThreadPoolExecutor(max_workers=5) as executor:
    results = list(executor.map(process_document, documents))

# Print results
for result in results:
    if result["success"]:
        print(f"✅ {result['file']}: {result['chunks']} chunks")
    else:
        print(f"❌ {result['file']}: {result['error']}")
```

---

## JavaScript / Node.js Examples

### Example 1: Using Fetch API

```javascript
// Synchronous chunking
async function chunkDocument(filePath) {
    const API_URL = "http://localhost:8000";
    const API_KEY = "dev-key-123";
    
    // Read file
    const fs = require('fs');
    const fileContent = fs.readFileSync(filePath);
    
    // Create form data
    const FormData = require('form-data');
    const form = new FormData();
    form.append('file', fileContent, 'document.txt');
    
    // Make request
    const response = await fetch(`${API_URL}/api/v1/chunk?chunk_mode=paragraph&chunk_size=1024`, {
        method: 'POST',
        headers: {
            'X-API-Key': API_KEY,
        },
        body: form
    });
    
    if (response.ok) {
        const result = await response.json();
        console.log(`Job ID: ${result.job_id}`);
        console.log(`Child Chunks: ${result.statistics.child_chunks}`);
        
        // Process chunks
        result.child_chunks.slice(0, 5).forEach((chunk, i) => {
            console.log(`\nChunk ${i + 1}:`);
            console.log(`  ID: ${chunk.chunk_id}`);
            console.log(`  Length: ${chunk.length} chars`);
        });
        
        return result;
    } else {
        throw new Error(`API Error: ${response.status}`);
    }
}

// Usage
chunkDocument('document.txt')
    .then(result => console.log('Success!'))
    .catch(error => console.error(error));
```

### Example 2: Using Axios

```javascript
const axios = require('axios');
const FormData = require('form-data');
const fs = require('fs');

async function chunkDocumentAsync(filePath) {
    const API_URL = "http://localhost:8000";
    const API_KEY = "dev-key-123";
    
    // Create form data
    const form = new FormData();
    form.append('file', fs.createReadStream(filePath));
    
    try {
        // Start async job
        const startResponse = await axios.post(
            `${API_URL}/api/v1/chunk-async`,
            form,
            {
                headers: {
                    'X-API-Key': API_KEY,
                    ...form.getHeaders()
                },
                params: {
                    chunk_mode: 'paragraph',
                    chunk_size: 1024
                }
            }
        );
        
        const jobId = startResponse.data.job_id;
        console.log(`Job started: ${jobId}`);
        
        // Poll for completion
        while (true) {
            const statusResponse = await axios.get(
                `${API_URL}/api/v1/job/${jobId}`,
                {
                    headers: { 'X-API-Key': API_KEY }
                }
            );
            
            const status = statusResponse.data;
            console.log(`Status: ${status.status} - ${status.progress}%`);
            
            if (status.status === 'completed') {
                console.log('✅ Processing complete!');
                return status.result;
            } else if (status.status === 'failed') {
                throw new Error(`Job failed: ${status.error}`);
            }
            
            await new Promise(resolve => setTimeout(resolve, 1000));
        }
    } catch (error) {
        console.error('Error:', error.message);
        throw error;
    }
}

// Usage
chunkDocumentAsync('document.txt')
    .then(result => {
        console.log(`Processed ${result.statistics.child_chunks} chunks`);
    })
    .catch(error => console.error(error));
```

---

## cURL Examples

### Synchronous Chunking

```bash
curl -X POST "http://localhost:8000/api/v1/chunk?chunk_mode=paragraph&chunk_size=1024&chunk_type=child" \
  -H "X-API-Key: dev-key-123" \
  -F "file=@document.txt"
```

### Asynchronous Chunking

```bash
# Start job
JOB_ID=$(curl -X POST "http://localhost:8000/api/v1/chunk-async?chunk_mode=paragraph&chunk_size=1024" \
  -H "X-API-Key: dev-key-123" \
  -F "file=@document.txt" \
  | jq -r '.job_id')

echo "Job ID: $JOB_ID"

# Check status
curl -X GET "http://localhost:8000/api/v1/job/$JOB_ID" \
  -H "X-API-Key: dev-key-123"
```

### Health Check

```bash
curl -X GET "http://localhost:8000/health"
```

---

## React / Frontend Example

```javascript
import React, { useState } from 'react';

function DocumentChunker() {
    const [file, setFile] = useState(null);
    const [result, setResult] = useState(null);
    const [loading, setLoading] = useState(false);
    
    const API_URL = "http://localhost:8000";
    const API_KEY = "dev-key-123";
    
    const handleFileChange = (e) => {
        setFile(e.target.files[0]);
    };
    
    const handleSubmit = async (e) => {
        e.preventDefault();
        
        if (!file) {
            alert('Please select a file');
            return;
        }
        
        setLoading(true);
        
        try {
            const formData = new FormData();
            formData.append('file', file);
            
            const response = await fetch(
                `${API_URL}/api/v1/chunk?chunk_mode=paragraph&chunk_size=1024`,
                {
                    method: 'POST',
                    headers: {
                        'X-API-Key': API_KEY
                    },
                    body: formData
                }
            );
            
            if (response.ok) {
                const data = await response.json();
                setResult(data);
            } else {
                alert('Error processing document');
            }
        } catch (error) {
            console.error('Error:', error);
            alert('Error: ' + error.message);
        } finally {
            setLoading(false);
        }
    };
    
    return (
        <div>
            <h1>Document Chunker</h1>
            
            <form onSubmit={handleSubmit}>
                <input 
                    type="file" 
                    accept=".txt,.md" 
                    onChange={handleFileChange}
                />
                <button type="submit" disabled={loading}>
                    {loading ? 'Processing...' : 'Chunk Document'}
                </button>
            </form>
            
            {result && (
                <div>
                    <h2>Results</h2>
                    <p>Parent Chunks: {result.statistics.parent_chunks}</p>
                    <p>Child Chunks: {result.statistics.child_chunks}</p>
                    <p>Processing Time: {result.processing_time.toFixed(2)}s</p>
                    
                    <h3>First 5 Chunks:</h3>
                    {result.child_chunks.slice(0, 5).map((chunk, i) => (
                        <div key={chunk.chunk_id} style={{border: '1px solid #ccc', padding: '10px', margin: '10px 0'}}>
                            <strong>Chunk {i + 1}</strong>
                            <p>ID: {chunk.chunk_id}</p>
                            <p>Length: {chunk.length} chars</p>
                            <pre>{chunk.content.substring(0, 200)}...</pre>
                        </div>
                    ))}
                </div>
            )}
        </div>
    );
}

export default DocumentChunker;
```

---

## Testing with Postman

### 1. Import Collection

Create a new Postman collection with these requests:

**Request 1: Health Check**
- Method: GET
- URL: `http://localhost:8000/health`

**Request 2: Synchronous Chunking**
- Method: POST
- URL: `http://localhost:8000/api/v1/chunk`
- Headers: `X-API-Key: dev-key-123`
- Body: form-data
  - Key: `file` (type: File)
  - Value: Select your document
- Params:
  - `chunk_mode`: `paragraph`
  - `chunk_size`: `1024`
  - `chunk_type`: `child`

**Request 3: Async Chunking**
- Method: POST
- URL: `http://localhost:8000/api/v1/chunk-async`
- Headers: `X-API-Key: dev-key-123`
- Body: form-data (same as above)

**Request 4: Check Job Status**
- Method: GET
- URL: `http://localhost:8000/api/v1/job/{{job_id}}`
- Headers: `X-API-Key: dev-key-123`

---

## Error Handling

### Common Errors

```python
# Example with proper error handling
import requests

try:
    response = requests.post(
        f"{API_URL}/api/v1/chunk",
        headers=headers,
        files=files,
        params=params,
        timeout=30  # 30 second timeout
    )
    
    response.raise_for_status()  # Raises HTTPError for bad status codes
    
    result = response.json()
    # Process result
    
except requests.exceptions.Timeout:
    print("Request timed out")
except requests.exceptions.ConnectionError:
    print("Connection error - is the API running?")
except requests.exceptions.HTTPError as e:
    if e.response.status_code == 400:
        print("Bad request - check your parameters")
    elif e.response.status_code == 403:
        print("Invalid API key")
    elif e.response.status_code == 500:
        print("Server error")
    else:
        print(f"HTTP error: {e}")
except Exception as e:
    print(f"Unexpected error: {e}")
```

---

## Best Practices

### 1. Use Async for Large Files

```python
# Good for files > 1MB
if file_size > 1_000_000:
    use_async_endpoint()
else:
    use_sync_endpoint()
```

### 2. Implement Retry Logic

```python
from tenacity import retry, stop_after_attempt, wait_exponential

@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=10)
)
def chunk_document_with_retry(file_path):
    # Your API call here
    pass
```

### 3. Cache Results

```python
import hashlib
import json

def get_cache_key(file_path, params):
    with open(file_path, 'rb') as f:
        file_hash = hashlib.md5(f.read()).hexdigest()
    return f"{file_hash}:{json.dumps(params, sort_keys=True)}"

cache = {}

def chunk_with_cache(file_path, params):
    key = get_cache_key(file_path, params)
    
    if key in cache:
        return cache[key]
    
    result = call_api(file_path, params)
    cache[key] = result
    return result
```

### 4. Monitor Rate Limits

```python
import time

class RateLimiter:
    def __init__(self, max_requests, time_window):
        self.max_requests = max_requests
        self.time_window = time_window
        self.requests = []
    
    def wait_if_needed(self):
        now = time.time()
        self.requests = [r for r in self.requests if now - r < self.time_window]
        
        if len(self.requests) >= self.max_requests:
            sleep_time = self.time_window - (now - self.requests[0])
            time.sleep(sleep_time)
        
        self.requests.append(now)

limiter = RateLimiter(max_requests=100, time_window=3600)

def chunk_document(file_path):
    limiter.wait_if_needed()
    # Make API call
```

---

## Integration Examples

### With LangChain

```python
from langchain.text_splitter import CharacterTextSplitter
import requests

def get_rag_chunks(file_path):
    """Get chunks from RAG API for LangChain"""
    with open(file_path, 'rb') as f:
        response = requests.post(
            "http://localhost:8000/api/v1/chunk",
            headers={"X-API-Key": "dev-key-123"},
            files={"file": f},
            params={"chunk_size": 1024}
        )
    
    result = response.json()
    return [chunk['content'] for chunk in result['child_chunks']]

# Use in LangChain
chunks = get_rag_chunks('document.txt')
# Continue with LangChain pipeline
```

### With Vector Database

```python
import requests
from pinecone import Pinecone
from openai import OpenAI

def process_and_store(file_path):
    # 1. Chunk document
    with open(file_path, 'rb') as f:
        response = requests.post(
            "http://localhost:8000/api/v1/chunk",
            headers={"X-API-Key": "dev-key-123"},
            files={"file": f}
        )
    
    chunks = response.json()['child_chunks']
    
    # 2. Embed chunks
    openai = OpenAI()
    embeddings = []
    for chunk in chunks:
        emb = openai.embeddings.create(
            input=chunk['content'],
            model="text-embedding-3-small"
        )
        embeddings.append(emb.data[0].embedding)
    
    # 3. Store in Pinecone
    pc = Pinecone()
    index = pc.Index("documents")
    
    vectors = [
        (chunk['chunk_id'], emb, {'content': chunk['content']})
        for chunk, emb in zip(chunks, embeddings)
    ]
    
    index.upsert(vectors=vectors)
```

---

## Next Steps

1. **Test the API** with the provided examples
2. **Integrate** into your application
3. **Monitor** performance and errors
4. **Optimize** based on your use case
5. **Scale** as needed

For more information, visit the API documentation at `/docs`.
