"""Runs Apify actors."""
import os

from apify_client import ApifyClient
from dotenv import load_dotenv

load_dotenv()


def run_actor(actor_id: str, run_input: dict) -> list:
    """Run an actor and return the items of its dataset"""
    token = os.getenv("APIFY_API_TOKEN")
    if not token:
        raise ValueError("APIFY_API_TOKEN is missing in .env")
    client = ApifyClient(token)
    print(f"Running {actor_id}")
    run = client.actor(actor_id).call(run_input=run_input)
    return list(client.dataset(run["defaultDatasetId"]).iterate_items())
