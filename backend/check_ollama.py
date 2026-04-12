#!/usr/bin/env python3
"""
Ollama Health Check and Setup Script
This script helps diagnose and fix common Ollama issues
"""

import subprocess
import sys
import time
import requests
import json

def run_command(command, shell=True):
    """Run a command and return the result"""
    try:
        result = subprocess.run(command, shell=shell, capture_output=True, text=True, timeout=30)
        return result.returncode == 0, result.stdout, result.stderr
    except subprocess.TimeoutExpired:
        return False, "", "Command timed out"
    except Exception as e:
        return False, "", str(e)
        def run_command(command, shell=True):
    """Run a command and return the result"""
    try:
        result = subprocess.run(command, shell=shell, capture_output=True, text=True, timeout=30)
        return result.returncode == 0, result.stdout, result.stderr
    except subprocess.TimeoutExpired:
        return False, "", "Command timed out"
    except Exception as e:
        return False, "", str(e)

def check_ollama_installed():
    """Check if Ollama is installed"""
    print("🔍 Checking if Ollama is installed...")
    success, stdout, stderr = run_command("ollama --version")
    if success:
        print(f"✅ Ollama is installed: {stdout.strip()}")
        return True
    else:
        print(f"❌ Ollama is not installed: {stderr}")
        print("📥 Please install Ollama from: https://ollama.ai/download")
        return False

def check_ollama_running():
    """Check if Ollama service is running"""
    print("\n🔍 Checking if Ollama service is running...")
    
    # Check if ollama process is running
    success, stdout, stderr = run_command("ollama list")
    if success:
        print("✅ Ollama service is running")
        models = stdout.strip().split('\n')[1:] if len(stdout.strip().split('\n')) > 1 else []
        if models:
            print(f"📋 Available models: {', '.join([m.split()[0] for m in models if m.strip()])}")
        else:
            print("⚠️  No models found. You may need to pull a model.")
        return True
    else:
        print(f"❌ Ollama service is not running: {stderr}")
        return False

def start_ollama_service():
    """Start Ollama service"""
    print("\n🚀 Starting Ollama service...")
    print("This will start Ollama in the background...")
    
    # Start ollama serve in background
    success, stdout, stderr = run_command("ollama serve")
    if success:
        print("✅ Ollama service started successfully")
        return True
    else:
        print(f"❌ Failed to start Ollama service: {stderr}")
        return False

def check_models():
    """Check available models and suggest installation"""
    print("\n🔍 Checking available models...")
    
    try:
        import ollama
        models = ollama.list()
        model_list = models.get('models', [])
        
        if not model_list:
            print("⚠️  No models found. Installing a lightweight model...")
            install_model("llama3.2:1b")  # Install a small, fast model
        else:
            print(f"✅ Found {len(model_list)} models:")
            for model in model_list:
                print(f"  - {model['name']}")
                
        return True
    except Exception as e:
        print(f"❌ Error checking models: {e}")
        return False

def install_model(model_name="llama3.2:1b"):
    """Install a model"""
    print(f"\n📥 Installing model: {model_name}")
    print("This may take a few minutes...")
    
    try:
        import ollama
        ollama.pull(model_name)
        print(f"✅ Model {model_name} installed successfully")
        return True
    except Exception as e:
        print(f"❌ Failed to install model: {e}")
        return False

def test_ollama_response():
    """Test if Ollama can generate responses"""
    print("\n🧪 Testing Ollama response generation...")
    
    try:
        import ollama
        response = ollama.generate(
            model="llama3.2:1b",
            prompt="Hello, how are you?",
            options={
                "temperature": 0.1,
                "num_predict": 50,
                "timeout": 10
            }
        )
        
        if response and response.get('response'):
            print("✅ Ollama is generating responses successfully")
            print(f"📝 Sample response: {response['response'][:100]}...")
            return True
        else:
            print("❌ Ollama is not generating valid responses")
            return False
            
    except Exception as e:
        print(f"❌ Error testing Ollama: {e}")
        return False

def main():
    """Main diagnostic function"""
    print("🔧 Ollama Health Check and Setup")
    print("=" * 50)
    
    # Step 1: Check if Ollama is installed
    if not check_ollama_installed():
        print("\n❌ Please install Ollama first and run this script again.")
        return False
    
    # Step 2: Check if Ollama is running
    if not check_ollama_running():
        print("\n🔄 Attempting to start Ollama service...")
        if not start_ollama_service():
            print("\n❌ Could not start Ollama service. Please start it manually:")
            print("   ollama serve")
            return False
        
        # Wait a moment for service to start
        print("⏳ Waiting for Ollama service to start...")
        time.sleep(3)
    
    # Step 3: Check models
    if not check_models():
        print("\n❌ Model check failed")
        return False
    
    # Step 4: Test response generation
    if not test_ollama_response():
        print("\n❌ Response generation test failed")
        return False
    
    print("\n🎉 All checks passed! Ollama should be working correctly.")
    print("\n📋 Next steps:")
    print("1. Restart your backend server")
    print("2. Try asking a question in the chat interface")
    print("3. Check the backend logs for any remaining issues")
    
    return True

if __name__ == "__main__":
    try:
        success = main()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\n⏹️  Check interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        sys.exit(1)

