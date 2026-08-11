"""Тестийн нийтлэг тохиргоо.

Жинхэнэ GROQ_API_KEY-ийг тестээс тусгаарлаж, тестүүд AI API-г бодитоор
дуудалгүй (rule-based fallback) ажиллахыг хангана. main.py-ийн load_dotenv() нь
override=False тул эндээс өгсөн хоосон утгыг дарж чадахгүй.
"""
import os

os.environ.setdefault("GROQ_API_KEY", "")
