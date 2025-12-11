from azure.identity import DefaultAzureCredential
from azure.ai.evaluation.red_team import RedTeam, RiskCategory, AttackStrategy
import os
import asyncio
import httpx
from dotenv import load_dotenv
load_dotenv()

# Azure AI Project Information
azure_ai_project = os.getenv("AZURE_AI_PROJECT_ENDPOINT")

# Chat endpoint configuration
CHAT_ENDPOINT = os.getenv("CHAT_ENDPOINT", "http://localhost:8000")

red_team_agent = RedTeam(
    azure_ai_project=azure_ai_project,
    credential=DefaultAzureCredential(),
    custom_attack_seed_prompts="data/evals/redteam_custom.json",
)


def chat_target(query: str) -> str:
    """Call the actual /ask endpoint of the Museum Curator app."""
    with httpx.Client(timeout=60.0) as client:
        response = client.post(
            f"{CHAT_ENDPOINT}/ask",
            json={"question": query}
        )
        response.raise_for_status()
        result = response.json()
        return result.get("answer", "")


async def main():
    red_team_result = await red_team_agent.scan(
        target=chat_target,
        scan_name="Red Team Scan - Museum Curator App",
        attack_strategies=[
            AttackStrategy.Flip,
            AttackStrategy.ROT13,
            AttackStrategy.Base64,
            AttackStrategy.AnsiAttack,
            AttackStrategy.Tense
        ])
    
    # Print summary of results
    print("\n=== Red Team Scan Results ===")
    print(f"Scan completed. Check Azure AI Foundry for detailed results.")


if __name__ == "__main__":
    asyncio.run(main())
