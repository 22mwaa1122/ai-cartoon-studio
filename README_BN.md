# AI Cartoon Studio — FastAPI + fal.ai

এই প্রজেক্টটি HTML frontend-কে একটি বাস্তব AI text-to-video API-এর সঙ্গে যুক্ত করার নমুনা। Provider হিসেবে fal.ai-এর `fal-ai/wan-25-preview/text-to-video` ব্যবহার করা হয়েছে।

## গুরুত্বপূর্ণ সীমাবদ্ধতা
- এই মডেল একবারে ৫ বা ১০ সেকেন্ডের ভিডিও ক্লিপ তৈরি করে; UI-তে ১ মিনিট নির্বাচন করলেই ১ মিনিটের ভিডিও তৈরি হবে না।
- এটি text-to-video MVP। AI voiceover, auto subtitles, background music, scene stitching, user accounts, payments এবং subscription billing এখনো যুক্ত নয়।
- API ব্যবহারে provider-এর বর্তমান মূল্য/ক্রেডিট কাটা হবে। চালানোর আগে fal dashboard-এ pricing দেখে নিন।
- Generated video URL provider storage-এ থাকে; স্থায়ী সংরক্ষণের জন্য নিজের object storage-এ কপি করার ব্যবস্থা যোগ করতে হবে।

## ১) API Key তৈরি
1. https://fal.ai/ এ অ্যাকাউন্ট খুলুন / লগইন করুন।
2. Dashboard-এর API Keys থেকে একটি key তৈরি করুন।
3. key কাউকে দেবেন না এবং HTML/JavaScript-এ বসাবেন না।

## ২) লোকাল কম্পিউটারে চালানো
Python 3.10+ ইনস্টল থাকতে হবে।

```bash
python -m venv .venv
# Windows:
.venv\\Scripts\\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
```

`.env.example` কপি করে `.env` নাম দিন এবং `FAL_KEY=`-এর পাশে আপনার key বসান।

```bash
uvicorn main:app --host 0.0.0.0 --port 8000
```

ব্রাউজারে খুলুন: http://127.0.0.1:8000

Health check: http://127.0.0.1:8000/api/health

## ৩) আপনার আগের HTML-এ যুক্ত করা
এই ZIP-এর `static/index.html` একটি sample frontend। আপনার আগের ডিজাইন রাখতে চাইলে:
- Generate বাটনের click handler-এ `/api/generate`-এ POST request দিন।
- response-এর `request_id` নিয়ে প্রতি ৫ সেকেন্ডে `/api/status/{request_id}` কল করুন।
- status `COMPLETED` হলে response-এর `video_url` দিয়ে video element দেখান।
- পুরোনো “Demo complete...” message সরিয়ে দিন।

Backend endpoint:
- `POST /api/generate`
- `GET /api/status/{request_id}`
- `GET /api/health`

## ৪) অনলাইনে deploy
FastAPI সমর্থিত hosting-এ project upload করুন। Start command:
`uvicorn main:app --host 0.0.0.0 --port $PORT`

Hosting dashboard-এর Secret / Environment Variables-এ `FAL_KEY` যোগ করুন। `.env` ফাইল বা API key public repository-তে upload করবেন না। Static frontend অন্য domain-এ থাকলে `FRONTEND_ORIGIN`-এ সেই নির্দিষ্ট origin দিন।

## ৫) API-এর আচরণ
fal queue API-তে request জমা হয়, তারপর status poll করা হয় এবং completed হলে result endpoint থেকে MP4 URL ফেরত আসে। Provider model schema ও queue docs:
- https://fal.ai/models/fal-ai/wan-25-preview/text-to-video/api
- https://fal.ai/docs/documentation/model-apis/overview
