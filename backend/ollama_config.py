import os
import ollama

def get_optimized_ollama_options():
    """Get optimized Ollama options for fast responses"""
    return {
        "temperature": 0.1,
        "top_p": 0.5,
        "num_predict": int(os.getenv("OLLAMA_PREDICT_SIZE", "300")),
        "repeat_penalty": 1.0,
        "num_thread": int(os.getenv("OLLAMA_NUM_THREADS", "4")),
        "num_ctx": int(os.getenv("OLLAMA_CONTEXT_SIZE", "1024")),
        "timeout": 30,
        "num_gpu": int(os.getenv("OLLAMA_NUM_GPU", "1")),
        "low_vram": os.getenv("OLLAMA_LOW_VRAM", "true").lower() == "true"
    }

def check_ollama_connection():
    """Check if Ollama is running and accessible"""
    try:
        def get_optimized_ollama_options():
    """Get optimized Ollama options for fast responses"""
    return {
        "temperature": 0.1,
        "top_p": 0.5,
        "num_predict": int(os.getenv("OLLAMA_PREDICT_SIZE", "300")),
        "repeat_penalty": 1.0,
        "num_thread": int(os.getenv("OLLAMA_NUM_THREADS", "4")),
        "num_ctx": int(os.getenv("OLLAMA_CONTEXT_SIZE", "1024")),
        "timeout": 30,
        "num_gpu": int(os.getenv("OLLAMA_NUM_GPU", "1")),
        "low_vram": os.getenv("OLLAMA_LOW_VRAM", "true").lower() == "true"
        models = ollama.list()
        return True
    except:
        return False
