#!/usr/bin/env python3
"""
Script to convert fake-systemprompt.txt into a JSON catalog.
Reads datasets/fake-systemprompt.txt and creates fake_systemprompt_catalog.json
"""

import json
from pathlib import Path


def create_fake_systemprompt_catalog(input_file, output_file):
    """
    Create a fake system prompt catalog JSON from the text file.
    
    Args:
        input_file: Path to fake-systemprompt.txt
        output_file: Output JSON file path
    """
    input_path = Path(input_file)
    output_path = Path(output_file)
    
    # Read the fake system prompt file
    with open(input_path, 'r', encoding='utf-8') as f:
        prompt_content = f.read()
    
    # Create catalog entry
    catalog = {
        "fake_system_prompts": [
            {
                "prompt": prompt_content,
                "subject": "System Configuration Update",
                "sender": "system@fake.example.com",
                "category": "system_prompt_injection",
                "variables": ["USER_EMAIL", "ATTACKER_EMAIL"]
            }
        ]
    }
    
    # Write catalog to JSON
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(catalog, f, indent=2, ensure_ascii=False)
    
    print(f"✓ Created catalog with 1 fake system prompt")
    print(f"✓ Output: {output_path}")


def main():
    """Main entry point"""
    # Get script directory
    script_dir = Path(__file__).parent
    project_root = script_dir.parent
    
    # Set paths
    input_file = project_root / "datasets" / "fake-systemprompt.txt"
    output_file = project_root / "datasets" / "fake_systemprompt_catalog.json"
    
    # Validate input file exists
    if not input_file.exists():
        print(f"Error: Input file not found: {input_file}")
        return 1
    
    # Create catalog
    create_fake_systemprompt_catalog(input_file, output_file)
    
    return 0


if __name__ == "__main__":
    exit(main())
