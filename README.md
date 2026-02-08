# Prompt Processing System

A production grade distributed prompt processing system for the assignment given. 
Implements features like semantic caching, durable execution (using Temporal) , rate limiting, etc. 

This is my submission for the Backend Assignment given a few days ago. 
README.md gives a general overview of my implementation, the architecture, how to start it on your local machine and curl prompts to test
the system's responses and robustness. 

Please refer to the DESIGN.md file in order to understand how I started work on this, why I made the choices that I did and a deep dive into all the 
design decisions and trade offs that were made along the way to make my submission as close to production grade as possible and according to the requirements

## Setup Instructions

### Prereqs
- Docker 

### Installation

```bash
git clone https://github.com/xt3jas/Prompt-Processing-System.git
cd Prompt-Processing-System
docker compose up --build
```

First build is going to take a few minutes but shall be faster after that. System's going to be ready to run when workers have been spun up.

### To verify after initialization

```bash
curl http://localhost:8000/health
```

### Stopping

```bash
docker compose down      # to stop containers
docker compose down -v   # to stop and delete data
```

## Architecture Overview

```
User facing client -> Fastapi ->  Temporal ->  Workers -> PostgreSQL and  pgvector
                                                  |
                                                  v
                    (Workers deal with embeddings, our semantic cache and the mock LLM)
```

**Workflow of my implementation:**
1. The user enters a prompt.
2. The prompt is sent to the fastapi endpoint.
3. FastAPI triggers a Temporal workflow with built it priority routing as asked in the assignment.
4. The worker generates embeddings of the prompt using 'sentence-transformers'.
5. The worker checks the semantic cache against the embedding using pgvector's similarity search. 
6. If theres a cache miss, the worker calls upon our mock LLM.
7. The result obtained is saved to our database for future caching purposes. Expect a huge decrease in response times
   if the same query occurs (explained in DESIGN.md)

**Priority Queue implementation:**
- prompt-queue-high - High priority requests
- prompt-queue-normal - Normal priority requests  
- prompt-queue-low - Low priority requests
This ensures proper routing of users and their  queries when this is used in prod. 

## Techstack chosen (General overview, design.md greatly explains it)
1. API: I chose FastAPI simply because of the fact that it has async support, uses pydantic validation and is something I've worked previously with.
2. Workflow: Temporal. Durable execution being chief among the reasons.
3. Database: Postgresql because of a mature ecosystem support while being ACID compliant and can handle our required read/write/update throughput as detailed
   in the assignment.
4. Embeddings: sentence-transformers. Mainly the industry standard. Also lightweight and runs entirely on the CPU.
5. Vector search: pgvecotr was the automatic choice as it's the native postgres extension and does well with cosine similarities searches.
6. Containerization: Docker. As required by the assignment. Reduces hassles of running this on machines other than mine greatly. 

## Useful API endpoints
1. /health. Implements the GET method. Used to check the current health status of the system to ensure if systems are running fine.
2. /metrics. Implements the GET method. Fetches 11 major system metrics. Stuff like total prompts, succesful prompts, cache hits, etc.
3. /process. Implements the POST method. Used to process a prompt by the user. This triggers the flow of events in my system . 

## Sample Curl Commands
Here are a few sample curl commands to test the system. Kindly make sure Docker is up and runnign first. 

### 1. Health Check
To verify if all components are up and running.
```bash
curl http://localhost:8000/health
```
Expect: `{"status": "healthy", "components": {"database": "connected", "worker": "running", "cache": "available"}}`

### 2. Metrics
See general system stats. 
```bash
curl http://localhost:8000/metrics
```
Expect: Stats on total prompts, succesful prompts, succesful cache hits, etc.

### 3. Enter a prompt with high priority
To submit a prompt and simulate high priority
```bash
curl -X POST http://localhost:8000/process \
  -H "Content-Type: application/json" \
  -d '{"user_id": "user1", "prompt_id": "test-001", "text": "Whats the capital of India", "priority": "high"}'
```
Expect: `{"status": "completed", "cached": false, "response": "Processed: What is machine learning?"}`

### 4. Enter a prompt with normal priority
To submit a prompt and simulate normal priority:
```bash
curl -X POST http://localhost:8000/process \
  -H "Content-Type: application/json" \
  -d '{"user_id": "user1", "prompt_id": "test-002", "text": "Explain neural networks", "priority": "normal"}'
```

### 5. Enter a prompt with low priority
To submit a prompt and simulate low priority.
```bash
curl -X POST http://localhost:8000/process \
  -H "Content-Type: application/json" \
  -d '{"user_id": "user2", "prompt_id": "test-003", "text": "NBA scores yesterday", "priority": "low"}'
```

### 6. To test semantic caching and cache hits. 
Run this after any of the prompts above. Make sure to use the same text as the prompt above. It'll be allotted a different prompt ID.
Will show cached:true and return the result way faster because cache hits.
```bash
curl -X POST http://localhost:8000/process \
  -H "Content-Type: application/json" \
  -d '{"user_id": "user3", "prompt_id": "cache-001", "text": "Explain neural networks", "priority": "normal"}'
```
Expect: cached:true with significantly lower return times as the response is returned from our semantic cache db instead of calling the mock LLM. 

### 7. To test idempotency
Run this after any of the prompts above. Use the same prompt id but the text can be entirely different. You will see the original
rsult being returned. Idempotency in action.
```bash
curl -X POST http://localhost:8000/process \
  -H "Content-Type: application/json" \
  -d '{"user_id": "user1", "prompt_id": "test-002", "text": "Completely different text here", "priority": "normal"}'
```
Expect: Returns the original "Explain neural networks" response because prompt_id already exists.

### 8.To test multiple concurrent requests (batch testing)
Test the system under load with multiple requests:
```bash
for i in 1 2 3 4 5; do
  curl -s -X POST http://localhost:8000/process \
    -H "Content-Type: application/json" \
    -d "{\"user_id\": \"batch\", \"prompt_id\": \"batch-00$i\", \"text\": \"Question $i\", \"priority\": \"normal\"}" &
done
wait
```

## Load Testing to hammer the endpoint and see graceful handling/ 

```bash
python scripts/load_test.py -n 50 -c 5 -p normal
```

## Project Structure

```
src/
├── api/main.py           # FastAPI endpoints
├── worker/
│   ├── main.py           # Worker entry point
│   ├── workflows.py      # Temporal workflow
│   └── activities.py     # Temporal activities
├── services/
│   ├── llm.py            # Mock LLM service
│   ├── cache.py          # Semantic cache
│   └── vectors.py        # Embedding service
├── models/prompt_log.py  # Sqlalchemy model for orm
└── core/
    ├── config.py         # Configuration
    └── database.py       # Database setup
```
