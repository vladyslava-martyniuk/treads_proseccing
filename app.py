from fastapi import FastAPI, BackgroundTasks, HTTPException
from pydantic import BaseModel
from typing import List, Optional
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor
import requests, math, statistics, time

app = FastAPI(title="Dashboard & Math API with Background Tasks")

results_store = {}  

# ---------- Models ----------
class CalcParams(BaseModel):
    n: Optional[int] = None
    start: Optional[int] = None
    end: Optional[int] = None
    array: Optional[List[float]] = None

class CalcRequest(BaseModel):
    operation: str
    params: CalcParams

# ---------- User Dashboard Background Task ----------
def safe_get(url):
    try:
        r = requests.get(url, timeout=3)
        r.raise_for_status()
        return r.json()
    except:
        return None

def dashboard_task(user_id: int):
    urls = {
        "profile": f"https://jsonplaceholder.typicode.com/users/{user_id}",
        "posts": f"https://jsonplaceholder.typicode.com/users/{user_id}/posts",
        "albums": f"https://jsonplaceholder.typicode.com/users/{user_id}/albums",
        "photos": f"https://jsonplaceholder.typicode.com/photos?userId={user_id}&_limit=10"
    }
    results = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {pool.submit(safe_get,url): key for key,url in urls.items()}
        for f in futures:
            results[futures[f]] = f.result()
    results_store[f"user_{user_id}"] = {
        "data": results,
        "stats": {
            "posts": len(results.get("posts") or []),
            "albums": len(results.get("albums") or []),
            "photos": len(results.get("photos") or []),
        },
        "time": round(time.time(),4)
    }

@app.get("/user-dashboard/{user_id}")
def user_dashboard(user_id: int, background_tasks: BackgroundTasks):
    """Запуск фонової задачі збору даних користувача"""
    background_tasks.add_task(dashboard_task, user_id)
    return {"message": f"Dashboard task started for user {user_id}. Check /user-result/{user_id}"}

@app.get("/user-result/{user_id}")
def user_result(user_id: int):
    key = f"user_{user_id}"
    if key in results_store:
        return results_store[key]
    return {"message": "Result not ready yet."}

# ---------- Math Background Task ----------
def factorial_worker(n): return math.factorial(n)
def primes_worker(start,end): return [x for x in range(start,end+1) if x>1 and all(x%d for d in range(2,int(x**0.5)+1))]
def stats_worker(arr): return {"mean":statistics.mean(arr),"median":statistics.median(arr),"std":statistics.pstdev(arr)}

def calculate_task(task_id: str, operation: str, params: CalcParams):
    start_time = time.time()
    with ProcessPoolExecutor() as pool:
        if operation=="factorial":
            result = pool.submit(factorial_worker,params.n).result()
        elif operation=="primes":
            result = pool.submit(primes_worker,params.start,params.end).result()
        elif operation=="stats":
            result = pool.submit(stats_worker,params.array).result()
        else:
            result = "Unknown operation"
    results_store[f"calc_{task_id}"] = {"operation": operation, "params": params.dict(), "result": result, "time": round(time.time()-start_time,4)}

@app.post("/calculate")
def calculate(background_tasks: BackgroundTasks, req: CalcRequest, task_id: str):
    """Запуск фонової математичної задачі"""
    background_tasks.add_task(calculate_task, task_id, req.operation, req.params)
    return {"message": f"Calculation task '{task_id}' started. Check /calc-result/{task_id}"}

@app.get("/calc-result/{task_id}")
def calc_result(task_id: str):
    key = f"calc_{task_id}"
    if key in results_store:
        return results_store[key]
    return {"message": "Result not ready yet."}
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app)