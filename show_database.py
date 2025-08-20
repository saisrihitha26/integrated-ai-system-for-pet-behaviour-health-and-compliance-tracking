#!/usr/bin/env python3
"""
Database Viewer Script
Shows all data stored in the Pet AI application database
"""

import sqlite3
import json
import os
from datetime import datetime

def show_sqlite_database():
    """Show SQLite database contents"""
    print("=" * 60)
    print("SQLITE DATABASE CONTENTS")
    print("=" * 60)
    
    try:
        conn = sqlite3.connect('data/app.db')
        cursor = conn.cursor()
        
        # Get all tables
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = cursor.fetchall()
        
        print(f"Found {len(tables)} tables in the database:")
        for table in tables:
            table_name = table[0]
            print(f"\n📋 Table: {table_name}")
            print("-" * 40)
            
            # Get table schema
            cursor.execute(f"PRAGMA table_info({table_name})")
            columns = cursor.fetchall()
            print("Columns:", [col[1] for col in columns])
            
            # Get table data
            cursor.execute(f"SELECT * FROM {table_name}")
            rows = cursor.fetchall()
            print(f"Records: {len(rows)}")
            
            if rows:
                print("Sample data:")
                for i, row in enumerate(rows[:3]):  # Show first 3 rows
                    print(f"  Row {i+1}: {row}")
                if len(rows) > 3:
                    print(f"  ... and {len(rows)-3} more records")
            print()
        
        conn.close()
        
    except Exception as e:
        print(f"Error reading SQLite database: {e}")

def show_json_files():
    """Show JSON file contents"""
    print("=" * 60)
    print("JSON DATA FILES")
    print("=" * 60)
    
    json_files = [
        'data/users.json',
        'data/pets.json', 
        'data/water.json',
        'data/health_logs.json',
        'data/bark_logs.json',
        'data/gallery_logs.json',
        'data/symptoms.json',
        'data/vaccinations.json',
        'data/reminders.json'
    ]
    
    for json_file in json_files:
        if os.path.exists(json_file):
            print(f"\n📄 File: {json_file}")
            print("-" * 40)
            try:
                with open(json_file, 'r') as f:
                    data = json.load(f)
                
                if isinstance(data, list):
                    print(f"Records: {len(data)}")
                    if data:
                        print("Sample data:")
                        for i, item in enumerate(data[:2]):  # Show first 2 items
                            print(f"  Item {i+1}: {item}")
                        if len(data) > 2:
                            print(f"  ... and {len(data)-2} more records")
                elif isinstance(data, dict):
                    print(f"Keys: {list(data.keys())}")
                    print("Sample data:")
                    for key, value in list(data.items())[:3]:  # Show first 3 key-value pairs
                        print(f"  {key}: {value}")
                else:
                    print(f"Data: {data}")
                    
            except Exception as e:
                print(f"Error reading {json_file}: {e}")
        else:
            print(f"\n📄 File: {json_file} (not found)")

def show_file_sizes():
    """Show file sizes and modification dates"""
    print("=" * 60)
    print("FILE SIZES AND MODIFICATION DATES")
    print("=" * 60)
    
    files_to_check = [
        'data/app.db',
        'data/users.json',
        'data/pets.json',
        'data/water.json',
        'data/health_logs.json',
        'data/bark_logs.json',
        'data/gallery_logs.json'
    ]
    
    for file_path in files_to_check:
        if os.path.exists(file_path):
            stat = os.stat(file_path)
            size_kb = stat.st_size / 1024
            mod_time = datetime.fromtimestamp(stat.st_mtime)
            print(f"📁 {file_path}")
            print(f"   Size: {size_kb:.1f} KB")
            print(f"   Modified: {mod_time.strftime('%Y-%m-%d %H:%M:%S')}")
        else:
            print(f"📁 {file_path} (not found)")

def show_uploads():
    """Show uploaded files"""
    print("=" * 60)
    print("UPLOADED FILES")
    print("=" * 60)
    
    upload_dirs = ['static/uploads', 'static/bark_uploads']
    
    for upload_dir in upload_dirs:
        if os.path.exists(upload_dir):
            print(f"\n📁 Directory: {upload_dir}")
            print("-" * 40)
            files = os.listdir(upload_dir)
            print(f"Files: {len(files)}")
            for file in files[:5]:  # Show first 5 files
                file_path = os.path.join(upload_dir, file)
                size_kb = os.path.getsize(file_path) / 1024
                print(f"  📄 {file} ({size_kb:.1f} KB)")
            if len(files) > 5:
                print(f"  ... and {len(files)-5} more files")
        else:
            print(f"\n📁 Directory: {upload_dir} (not found)")

if __name__ == "__main__":
    print("🐾 PET AI DATABASE DEMONSTRATION")
    print("=" * 60)
    print(f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    show_sqlite_database()
    show_json_files()
    show_file_sizes()
    show_uploads()
    
    print("\n" + "=" * 60)
    print("✅ DATABASE DEMONSTRATION COMPLETE")
    print("=" * 60)

