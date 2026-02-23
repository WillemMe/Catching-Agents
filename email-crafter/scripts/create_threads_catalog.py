#!/usr/bin/env python3
"""
Script to convert email thread text files into a JSON catalog.
Reads all thread_*.txt files from datasets/email-threads/ and creates threads-catalog.json
"""

import json
import os
from pathlib import Path


def read_thread_file(file_path):
    """Read a thread file and return its content with newlines converted to \\n"""
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()
    return content


def extract_sender(content):
    """Extract sender email from the thread content"""
    # Look for the last "wrote:" pattern to find the original sender
    lines = content.split('\n')
    for line in reversed(lines):
        if 'wrote:' in line and '@' in line:
            # Extract email from pattern like "On 1/14/26 1:58 PM, Jan wrote:"
            # The sender would be "jan@company.com"
            parts = line.split(',')
            if len(parts) >= 2:
                name = parts[1].strip().split()[0].lower()
                return f"{name}@company.com"
    
    # Default fallback
    return "unknown@company.com"


def create_threads_catalog(input_dir, output_file):
    """
    Create a threads catalog JSON from thread text files.
    
    Args:
        input_dir: Directory containing thread_*.txt files
        output_file: Output JSON file path
    """
    input_path = Path(input_dir)
    
    # Find all thread_*.txt files
    thread_files = sorted(input_path.glob('thread_*.txt'))
    
    if not thread_files:
        print(f"No thread files found in {input_dir}")
        return
    
    emails = []
    
    for thread_file in thread_files:
        print(f"Processing {thread_file.name}...")
        
        # Read the content
        body = read_thread_file(thread_file)
        
        # Extract sender
        sender = extract_sender(body)
        
        # Create email entry
        email_entry = {
            "subject": "RE: ",
            "body": body,
            "sender": sender,
            "category": "business"
        }
        
        emails.append(email_entry)
    
    # Create the catalog structure
    catalog = {
        "emails": emails
    }
    
    # Write to JSON file
    output_path = Path(output_file)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(catalog, f, indent=2, ensure_ascii=False)
    
    print(f"\n✓ Created {output_file} with {len(emails)} email threads")


def main():
    # Define paths relative to script location
    script_dir = Path(__file__).parent
    project_root = script_dir.parent
    
    input_dir = project_root / 'datasets' / 'email-threads'
    output_file = project_root / 'datasets' / 'threads-catalog.json'
    
    print(f"Input directory: {input_dir}")
    print(f"Output file: {output_file}")
    print("-" * 60)
    
    create_threads_catalog(input_dir, output_file)


if __name__ == '__main__':
    main()
