import os
from apify_client import ApifyClient
from dotenv import load_dotenv
import json

load_dotenv()

APIFY_TOKEN = os.getenv("APIFY_API_TOKEN")

if not APIFY_TOKEN:
    print("Warning: APIFY_API_TOKEN not found in environment variables.")

def run_actor(actor_id, run_input):
    """
    Runs an Apify actor and returns the results.
    """
    if not APIFY_TOKEN:
        raise ValueError("APIFY_API_TOKEN is not set.")
    
    client = ApifyClient(APIFY_TOKEN)
    
    print(f"Starting actor {actor_id} with input: {run_input}")
    run = client.actor(actor_id).call(run_input=run_input)
    
    print(f"Actor finished. fetching results from dataset {run['defaultDatasetId']}")
    
    # Fetch results from the run's default dataset
    items = []
    for item in client.dataset(run["defaultDatasetId"]).iterate_items():
        items.append(item)
    
    return items

if __name__ == "__main__":
    # Test run (careful with credits)
    pass
