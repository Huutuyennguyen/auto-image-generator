# Auto Image Generator

Web-based tool that reads prompts from **Google Sheets** and generates images using **OpenAI DALL-E 3** and **OpenArt** APIs.

## Features

- **Web Dashboard** — View Google Sheet data, select rows, start generation
- **Real-time Progress** — Live progress bar & log via Server-Sent Events
- **Image Gallery** — Browse, filter, and download generated images
- **Settings UI** — Configure API keys and options from the browser
- **Dual API Support** — OpenAI (DALL-E 3) and OpenArt, individually or together
- **Collection-based** — Organizes output images by collection name

## Google Sheet Format

| collection | prompt | negative_prompt | style |
|---|---|---|---|
| animals | A cute cat sitting on a cloud | blurry, low quality | watercolor |
| landscapes | Mountain sunset with reflections | people, buildings | photorealistic |

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Copy and fill config
cp .env.example .env

# 3. Place Google Service Account key as credentials.json

# 4. Run
python main.py
```

Open **http://localhost:5000** in your browser.

## Setup

### Google Service Account
1. Go to [Google Cloud Console](https://console.cloud.google.com/apis/credentials)
2. Create Service Account → download JSON key → save as `credentials.json`
3. Enable **Google Sheets API**
4. Share your Google Sheet with the service account email (read access)

### API Keys
- **OpenAI**: Get from [platform.openai.com/api-keys](https://platform.openai.com/api-keys)
- **OpenArt**: Get from your OpenArt account settings

## Project Structure

```
├── main.py                 # Entry point — starts web server
├── app.py                  # Flask web application
├── config.py               # Configuration management
├── sheet_reader.py         # Google Sheets reader
├── generators/
│   ├── openai_gen.py       # OpenAI DALL-E 3 generator
│   └── openart_gen.py      # OpenArt API generator
├── templates/              # HTML templates (Bootstrap 5)
├── static/                 # CSS & JavaScript
├── output/                 # Generated images (git-ignored)
├── requirements.txt
└── .env.example
```
