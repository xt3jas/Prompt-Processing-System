# DESIGN.md

This file intends to be a deep dive for my submission of the Prompt Processing System as required in the assignment. I learnt a lot over the days spent developing this. Some key takeaways
were good design patterns and efficient architectural designs while acknowledging tradeoffs. These have been explained below. 

## What was required
The assignment required implementation of a service that receives a high volume of prompt requests.
The constraints were implementing durable execution, prompt requests through REST API, implemntation of semantic caching and maintaining idempotency while including observability metrics too. 
This is not to mention that th system obviously had to be reliable while handling crashes gracefully. 
I also implemented e2e tests and load tests. 

All of these were implemented and have been deconstructed below. 


### Core architecture and philosophies

Instead of a monolithic, prone-to-failure architecture, I implemented a more efficient event driven architecture. 

```

User facing client --> API --> Temporal governed workflow --> Workers (Embeddings, Semantic Cache, Mock LLM, Persistence) --> DB (postgres and pgvector) + Semantic Cache + Mock LLM     

```
This approach ensures that this system is highly production grade and guarantees several things:
a. No user prompt requests are lost even if a crash occurs at any point in our workflow.

b. It complies to all rate limits that might exist in the real world when this system is used in prod.

c. Also allows for strong observability by separating all concerns to isloate and rectify any problems that may arise.

d. This also makes my architecture horizontally scalable as we could potentially add as many workers as needed based on our workload and Temporal in itself is highly horizontally scalable. 

  Our API itself doesn't have a business logic since all it does is validate the JSON and hand it off to Temporal.
   
   This means that in a real life prod environment, we could simply add more of these API containers behind a load balancer. From thereon, this entire processing system will scale easily.


---

## Technology Choices & Justification

### Workflow orchestration by Temporal
#### Why Temporal?
  a. I chose Temporal over alternatives like Celery or making a custom queue for a few reasons. 
  Temporal was the obvious choice as I was told that it's used in prod at Rumik and thus I decided to gain exposure to it.
  
  b. Another major reason was Durable Execution (as mentioned in the assignment) that Temporal promises. 
  Basically, Temporal keeps a record of the state of the workflow in a sort of an event history. So in high throughput environments, if a worker ever crashes, Temporal
  shifts the workflow over to another worker which then resumes onwards with the work. To our end-user, it looks flawless and without any interruptions. 

  On the other hand, Celery has a very fire and forget outlook. Basically, if a Celery workflow were to crash our system would have had to replay it's entire history
  before resuming the same task. This greatly increases compute overhead and the crash becomes noticeable to our end-users. 

  c. Temporal also has a built in rate limiter which nailed our rate limiting qualms. So instead of writing a complex rate limiter (distributed locking or token buckets avoided)
     or using some other tools to include rate limits which might've also added complexity, I used Temporal's inbuilt rate limit logic. 
     This allowed my system to satisfy the required 300 reqs/min criteria (or about 5 reqs/sec) just by one line in the workers/main.py file:
     
     ```
     max_task_queue_activities_per_second = 5
     ```
     
---

### Database: PostgreSQL 15 + pgvector
I chose Postgres over other contemporary databases like Redis or MongoDB for a few reasons. Among these is the fact that Postgres is entirely ACID compliant whereas Redis isnt. This prevents partial writes to our db.
On the other hand, Postgres has native support for vector searches through pgvector. While Mongodob does support it, it's done in a cloud environment which isn't helpful when right now, our system is running on 
my local docker container. 

While Redis is the industry standard for caching, using it along with Postgres decreased consistency since we would have to write in 2 places at once. This increases the points of failure and should be avoided.
Hence, postgres ensures that both the metadata and vector are written in the same db and in the same transaction. 

The assignment mentioned that we're going to have a write-heavy workload (3:1 reads to writes) and hence Postgres was the best choice due to it's implementation of MVCC that allows
multiple transacations to occur at the same time without affecting each other in the database. It can replicate this logic at great scale. 

Another reason I chose Postgres was that we wanted to build in observability metrics. Postgres was simply the logical choice for our /metrics endpoint. Thi is because Redis is a key value store. Hence, to build in any
sort of metrics, we would've needed to create that key beforehand. Whereas we're already saving our entire logs on Postgres and our metrics are basically SQL queries on the logs. Thus while accounting for simple metrics would've
been easy on Redis as well, complex queries are where Postgres is better. Total_prompts would've needed just a key on redis as well but assuming I come up with wanting to view a relatively complex metric such as 'cache hit rate for high priority queries
from 'xyz' region in the last 15 minutes' it would be difficult on Redis since we would need the foresight to create keys for every single of these beforehand whereas on postgres, this would be a simple SQL query on our already saved audit logs to our db.

**Tradeoffs**: There are a couple of tradeoffs that I acknowldege. 
1. Because redis is an in-memory db storing data on the RAM, it's quite faster than postgres which writes to the disk. On a big scale, using Postgres would result in slower speeds. However,I believe that this is masked
   LLM as our main bottleneck is the time the LLM takes to process and respond to the query rather than the speeds of the db themselves. So while, Redis would be exponentially faster the delay that Postgres would cause would be masked by the LLM.

2. Let's say we scale to lots of requests (in the order of 100k, etc.). For our metrics, running SQL queries on the Postgres Db would be too slow and take add overhead.
   However we could at that scale move our metric capture to platforms like Prometheus and Grafana. 

---

### Embeddings: sentence-transformers
I opted for sentence-transformers because it's simply the industry standard for its semantic similarity performance. It's also quite small in size and fast of the CPU as well. 
Basically, it has a decent balance between accuracy and storage. 

One design pattern that I opted for here is using a Singleton loading patter. Basically, our embedding model would load only once for a worker when it's spun up to avoid repeated overhead
and consumption of memory. So instead of the model being loaded for everytime there's an API call, our model loads from the memory only once and all subsequent tasks look for the model in the
same memory address. This also allows us to mitigate problems related to cold start. It pays the cost of increased loading times only once when the system is started and not whenever a user sends a query. 

---

### API Framework: FastAPI

I opted for Fastapi because I've had prior experience with using it on a few personal projects and for hackathons and it's also the industry standard for the most part. It also performs well
at high throughputs. 

---

## Schema Design
I designed the Schema as a single table that's optimized for relational and vector queries. 
it accounts for the following:
prompt_id

user_id

text

embedding

response

is_cached

hit_count

execution_time_ms

created_at

---

### Idemopotency implementation 
I implemented checks for idempotency using the prompt_id constraint whenever a prompt a sent out. This ensures that duplicate requests from users will get the same prompt_id and thus
wouldn't be able to create multiple entires in the same db. Idempotency can be seen in action using the curl commands mentioned in the README. 

---

## API Layer Design

The API layer has been designed as per the assignment's requirement. 
### POST /process 
For such a request to be validated the following fields are required:
user_id

prompt_id

text (the query itself)

priority (high/normal/low)

This validation occurs before the workflow is executed. 

#### Priority Routing (implemented as per the assignment)
Requests with different priorities as mentioned initially are routed to their respective, specific queues using Temporal's inbuilt priority queues implementation. 
These Temporal queues are prompt-queue-high, prompt-queue-normal and prompt-queue-low. 

---

### GET /health

Checks for the database connectivity, status of our system's Temporal client, etc. Presents a general overview of the system's health status. 

---

### GET /metrics

It records 11 metrics that include total prompts, cache hits, cache misses, latency, etc. This greatly increases the observability of this system. Owing to it's modular implementation, 
as mentioned above, we can always include more metrics in this system as we scale exponentially.

---

## The Parallel Processing Engine 

### Horizontal Parallelism

Temporal workers execute activities concurrently. This is shown in the code snippet below. 

```python
max_concurrent_activities = 5
```

To scale horizontally, we can simply add multiple containers for an increased throughput. 

### Rate limiting strategy 
To implement rate limiting as asked in the assignment, I took two approaches. Instead of creating a custom rate limiter or using external tools, I used Temporal's inbuilt worker rate limit
feature which ensures system wide rate limiting as it rate limits the task queue. No additional or custom rate limiters were used. 
As asked in the assignment, I also implemented a rate limiter in the mock LLM just to simulate how rate limits would work in a real provider and to test my system against those rate limits. 

---

## The total workflow

```
Step 1 Prompt by the user (validated by fastapi)
    ↓
Step 2 → Generate embeddings (made to be CPU intensive instead of GPU intensive due to the
         capabilities of the machines this system would run on in the container)
    ↓
Step 3 → Semantic Cache working
         Similarity= 1 − cosine_distance
         Threshold > 0.9 (If hit, return the cached response and increment the hit count or else move to step 4)
     
    ↓
Step 4 → Call on the mock LLM (simulates retry policies, exponential backoff, and latency just like a real provider)
    ↓
Step 5 → Persist Result (Response and execution metadata is written to the db)
```

### Error handling strategy

There are a few strategies I adopted to ensure the system handles errors well. While Temporal obviously does the heavy lifting with durable execution, individual
stags of the system too have their own strategies.
a. The cache lookup is made to be retry safe.

b. The mock LLM calls implement exponential backoff. I set the coefficient to 2 to that it tires in orders like 2s, 4s, 8s, 16s, 32s, etc. instead of hardcoding a normal
backoff that retries in every 1s or 2s. While this won't affect the mock LLM, real LLM providers could entirely result in bad calls or even increased expenses.

c. Persistence is handled well as the db I chose, postgres is ACID compliant. This ensures clear separation of concerns as both audit logs and vector embeddings of the semantic cache
never go out of sync and are properly written to the db. 

---

## Semantic cache
We log the semantic cache vectors in the db itself. On cache hit, the result is retrived directly from our db. 

### Cache Hit Rate Tracking
We calculate cache hits for the metrics endpoint as follows: 
```
cache_hit_rate = hits / total_prompts
```

### Cache tradeoffs
I acknowlege a trade off which is that there's no cache eviction strategy in place right now. At scale, this would lead to high cache usage in our db. However,
this can be solved by using strategies like LRU (least recrntly used) or time based expiration to clear up cache space in the db. 

---

## Mock LLM design:
The mock LLM used simulates constraints that a real provider would have as per the assignment. These are a 200-500ms latency, 5% random failures and strict rate limits.
This also helps us check and ensure our worker resilience. 

---

## Crash recovery and implementation of durable exection:
If a woker crashes mid task execution, Temporal keeps a record of the state of the workflow and then queues it again. This is then picked up by a different worker and
the workflow continues uninterrupted.

---

## Idempotency implemntation
I've tried implementing idempotency by two strict ways. The first is that each prompt from the user is allotted a 'prompt_id'. Duplicate execution of another prompt with 
the same prompt_id is prevented. 
Another way is placing constraints in the db. Duplicate persistences of prompts with the same prompt id are rejected. 

---

## Priority queue
Implemented a priority queue as asked in the assignment as explained above.

**Tradeoff** The only slight tradeoff we might have here are increased resource and compute costs and prompts are processed in three different worker queues as per their 
order of priority. 

---

## Scalability measures
There are a few measures undertaken to ensure the scalability. This proves that my system can be used at scale in prod in its current state.

### Temporal workers scaling

Workers can scale independently without any coordination overhead.

### Db scaling

Postgres can be easily scaled as well. 

### Embedding scalability

The model can be offloaded to the GPU instead of the CPU for better processing at scale. 

---

## Testing strategy
I've included a few tests as per the assignment's requirements. Unit tests have been written to cover the embedding service, caching and
rate limiting. Integration testing does takes the entire system and runs an entire, e2e prompt processing run on it. 

As per the assignment, I've also included a Load test that hammers the endpoints and shows graceful handling and proves the system's resilience.
These tests can be run using the curl commands given in the readme. 

---

## Evaluation criteria mapping
To show that my project lines up with the evaluation criteria, I've mapped them with the evaluation metric and the implementation below. 
a. Architecture: Event driven workflows with proper separation of concerns and smart architectural measures such as singleton model loading. 
b. Resilience: Through Temporal implementation, retry and exponential backoff policies.
c. Code Quality: Modular code with Claude driven code reviews after every few stages. 
d. Testing: Unit, integration and load tests included.
e. Documentation: README and DESIGN
f. Operational Readiness: With proper audit logs, health checks using /health and comprehensive metrics at a glance using /metrics.

---

## Some known tradeoffs and limitations (for now)
There are a few limitations with the system at the moment. However, these can be easily rectified. Some of these tradeoffs are a lack
of a proper cache eviction strategy above. Also embedding drift has not been handled and the rate limits are static whereas ideally,I assume
that they should be dynamic in a real world environment. 


---

## Conclusion
I hope that my iteration of the prompt processing system fits all the requirements and exceeds expectations. 

