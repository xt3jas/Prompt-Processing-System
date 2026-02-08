# load test script  that hammers the endpoint and reports metrics

import argparse
import json
import random
import string
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from typing import List
import urllib.request


@dataclass
class RequestResult:
    success: bool
    latency_ms: float
    cached: bool
    retry_count: int = 0
    error: str = ""


def generate_prompt() -> str:
    topics = [
        "Capital of India",
        "What is ML",
        "What is a MOSFET",
        "Describe neural networks",
        "What is cloud computing",
        "Who wrote Harry Potter",
        "How do compilers work",
        "NBA scores today",
        "What is Kubernetes",
        "What is serverless computing",
    ]
    return random.choice(topics) + " " + "".join(random.choices(string.ascii_lowercase, k=5))


def make_request(api_url: str, user_id: str, priority: str) -> RequestResult:
    prompt_id = f"load-{uuid.uuid4()}"
    payload = {
        "user_id": user_id,
        "prompt_id": prompt_id,
        "text": generate_prompt(),
        "priority": priority,
    }
    
    start = time.time()
    try:
        req = urllib.request.Request(
            f"{api_url}/process",
            data=json.dumps(payload).encode('utf-8'),
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode('utf-8'))
            latency = (time.time() - start) * 1000
            return RequestResult(
                success=data.get("status") == "completed",
                latency_ms=latency,
                cached=data.get("cached", False),
                retry_count=data.get("retry_count", 0),
            )
    except Exception as e:
        latency = (time.time() - start) * 1000
        return RequestResult(success=False, latency_ms=latency, cached=False, error=str(e)[:100])


def run_load_test(api_url: str, total_requests: int, concurrency: int, priority: str) -> List[RequestResult]:
    user_id = f"loadtest-{uuid.uuid4().hex[:8]}"
    results = []
    
    print(f"\n{'='*50}")
    print(f" Load Test: {total_requests} requests @ {concurrency} concurrent")
    print(f" API: {api_url}")
    print(f" Priority: {priority}")
    print(f"{'='*50}\n")
    
    with ThreadPoolExecutor(max_workers=concurrency) as executor:
        futures = [executor.submit(make_request, api_url, user_id, priority) for _ in range(total_requests)]
        completed = 0
        for future in as_completed(futures):
            results.append(future.result())
            completed += 1
            if completed % 10 == 0 or completed == total_requests:
                print(f"Progress: {completed}/{total_requests} ({100*completed//total_requests}%)")
    
    return results


def print_report(results: List[RequestResult]):
    if not results:
        print("No results")
        return
    
    successful = [r for r in results if r.success]
    failed = [r for r in results if not r.success]
    cached = [r for r in results if r.cached]
    total_retries = sum(r.retry_count or 0 for r in successful)
    latencies = sorted([r.latency_ms for r in successful]) if successful else [0]

    print(" LOAD TEST REPORT")
    print(f"\n  Total:       {len(results)}")
    print(f"  Successful:  {len(successful)} ({100*len(successful)//len(results)}%)")
    print(f"  Failed:      {len(failed)} ({100*len(failed)//len(results)}%)")
    print(f"  Cache Hits:  {len(cached)} ({100*len(cached)//len(results) if results else 0}%)")
    print(f"  Retries:     {total_retries}")
    print(f"\n  Latency (ms):")
    print(f"    Min: {min(latencies):.2f}")
    print(f"    Max: {max(latencies):.2f}")
    print(f"    Avg: {sum(latencies)/len(latencies):.2f}")
    
    if failed:
        print(f"\n  Errors (sample):")
        for r in failed[:3]:
            print(f"    - {r.error}")
    print()


def main():
    parser = argparse.ArgumentParser(description="Load test the prompt processing API")
    parser.add_argument("--url", default="http://localhost:8000", help="API base URL")
    parser.add_argument("-n", "--requests", type=int, default=50, help="Total requests")
    parser.add_argument("-c", "--concurrency", type=int, default=5, help="Concurrent requests")
    parser.add_argument("-p", "--priority", default="normal", choices=["high", "normal", "low"])
    args = parser.parse_args()
    
    results = run_load_test(args.url, args.requests, args.concurrency, args.priority)
    print_report(results)


if __name__ == "__main__":
    main()
