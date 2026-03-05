import os
import json
from flask import Flask, request, jsonify, render_template
from flask_cors import CORS
import google.generativeai as genai
from google.cloud import speech_v1p1beta1 as speech
import base64
from dotenv import load_dotenv
from gtts import gTTS
import tempfile
from agent_system import GovernmentSchemeAgent

# Load environment variables
load_dotenv()

app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": "*"}})

# Configure Gemini API
GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')
if not GEMINI_API_KEY:
    raise ValueError("GEMINI_API_KEY not found in environment variables")
genai.configure(api_key=GEMINI_API_KEY)

# Auto-detect available models
print("\n=== Detecting Available Gemini Models ===")
model = None
available_models = []

try:
    for m in genai.list_models():
        if 'generateContent' in m.supported_generation_methods:
            model_name = m.name.replace('models/', '')
            available_models.append(model_name)
            print(f"  ✓ Found: {model_name}")
except Exception as e:
    print(f"  ✗ Error listing models: {e}")

# Try to use the first available model
if available_models:
    for model_name in available_models:
        try:
            print(f"\n  Trying to use: {model_name}")
            model = genai.GenerativeModel(model_name)
            test = model.generate_content("Hi")
            print(f"  ✅ Successfully initialized: {model_name}\n")
            break
        except Exception as e:
            print(f"  ✗ Failed: {str(e)[:100]}")
            continue

if model is None:
    raise ValueError("Could not initialize any Gemini model. Please check your API key and internet connection.")

# Set Google Cloud credentials
GOOGLE_APPLICATION_CREDENTIALS = os.getenv('GOOGLE_APPLICATION_CREDENTIALS')
if not GOOGLE_APPLICATION_CREDENTIALS:
    raise ValueError("GOOGLE_APPLICATION_CREDENTIALS not found in environment variables")

if not os.path.isabs(GOOGLE_APPLICATION_CREDENTIALS):
    GOOGLE_APPLICATION_CREDENTIALS = os.path.join(os.path.dirname(__file__), GOOGLE_APPLICATION_CREDENTIALS)

if not os.path.exists(GOOGLE_APPLICATION_CREDENTIALS):
    raise FileNotFoundError(f"Google Cloud credentials file not found: {GOOGLE_APPLICATION_CREDENTIALS}")

os.environ['GOOGLE_APPLICATION_CREDENTIALS'] = GOOGLE_APPLICATION_CREDENTIALS

# Initialize Google Speech client
speech_client = speech.SpeechClient()

# Store active agent sessions
agent_sessions = {}

def text_to_speech(text, language):
    """Convert text to speech and return base64 encoded audio"""
    try:
        tts_lang_map = {
            'hindi': 'hi',
            'kannada': 'kn',
            'tamil': 'ta',
            'telugu': 'te',
            'malayalam': 'ml',
            'bengali': 'bn',
            'marathi': 'mr',
            'odia': 'or'
        }
        
        lang_code = tts_lang_map.get(language, 'hi')
        tts = gTTS(text=text, lang=lang_code, slow=False)
        
        with tempfile.NamedTemporaryFile(delete=False, suffix='.mp3') as temp_audio:
            tts.save(temp_audio.name)
            temp_audio_path = temp_audio.name
        
        with open(temp_audio_path, 'rb') as audio_file:
            audio_data = audio_file.read()
            audio_base64 = base64.b64encode(audio_data).decode('utf-8')
        
        os.unlink(temp_audio_path)
        return audio_base64
        
    except Exception as e:
        print(f"TTS Error: {e}")
        return None


@app.route('/')
def home():
    """Serve the main interface"""
    return render_template('index.html')


@app.route('/start_session', methods=['POST'])
def start_session():
    """Initialize a new agent session"""
    try:
        data = request.json
        session_id = data.get('session_id')
        language = data.get('language', 'hindi')
        
        # Create new agent for this session
        agent = GovernmentSchemeAgent(model, language)
        agent_sessions[session_id] = agent
        
        # Get initial greeting
        initial_message = agent.get_initial_greeting()
        
        # Convert to speech
        audio_base64 = text_to_speech(initial_message, language)
        
        return jsonify({
            'status': 'success',
            'session_id': session_id,
            'message': initial_message,
            'audio': audio_base64,
            'agent_state': agent.get_state_summary()
        })
    except Exception as e:
        print(f"Error in start_session: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'status': 'error', 'message': str(e)}), 500


@app.route('/transcribe_audio', methods=['POST'])
def transcribe_audio():
    """Transcribe audio using Google Speech-to-Text"""
    try:
        data = request.json
        audio_content = base64.b64decode(data['audio'])
        language = data.get('language', 'hindi')
        
        language_map = {
            'hindi': 'hi-IN',
            'kannada': 'kn-IN',
            'tamil': 'ta-IN',
            'telugu': 'te-IN',
            'malayalam': 'ml-IN',
            'bengali': 'bn-IN',
            'marathi': 'mr-IN',
            'odia': 'or-IN'
        }
        
        language_code = language_map.get(language.lower(), 'hi-IN')
        
        audio = speech.RecognitionAudio(content=audio_content)
        config = speech.RecognitionConfig(
            encoding=speech.RecognitionConfig.AudioEncoding.WEBM_OPUS,
            sample_rate_hertz=48000,
            language_code=language_code,
            enable_automatic_punctuation=True,
            model='latest_long'
        )
        
        response = speech_client.recognize(config=config, audio=audio)
        
        if not response.results:
            return jsonify({'status': 'error', 'message': 'No speech detected'})
        
        transcript = response.results[0].alternatives[0].transcript
        confidence = response.results[0].alternatives[0].confidence
        
        return jsonify({
            'status': 'success',
            'transcript': transcript,
            'confidence': confidence
        })
        
    except Exception as e:
        print(f"Transcription error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'status': 'error', 'message': str(e)})


@app.route('/send_message', methods=['POST'])
def send_message():
    """Process user message through the agent"""
    try:
        data = request.json
        session_id = data.get('session_id')
        user_message = data.get('message')
        
        if session_id not in agent_sessions:
            return jsonify({'status': 'error', 'message': 'Session not found'})
        
        agent = agent_sessions[session_id]
        
        # Process message through agent
        response = agent.process_user_input(user_message)
        
        # Convert response to speech
        audio_base64 = text_to_speech(response['message'], agent.language)
        
        return jsonify({
            'status': 'success',
            'message': response['message'],
            'audio': audio_base64,
            'agent_state': agent.get_state_summary(),
            'tools_used': response.get('tools_used', []),
            'reasoning': response.get('reasoning', '')
        })
        
    except Exception as e:
        print(f"Error in send_message: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'status': 'error', 'message': str(e)})


@app.route('/end_session', methods=['POST'])
def end_session():
    """End agent session"""
    data = request.json
    session_id = data.get('session_id')
    
    if session_id in agent_sessions:
        del agent_sessions[session_id]
    
    return jsonify({'status': 'success'})


@app.route('/api/schemes', methods=['GET'])
def get_schemes():
    """Get all available schemes"""
    schemes = {
            'PM-KISAN': {
                'name': 'PM-KISAN (Pradhan Mantri Kisan Samman Nidhi)',
                'eligibility': {
                    'income_max': 500000,
                    'occupation': 'farmer',
                    'land_required': True
                },
                'benefit': 'Rs. 6000 per year',
                'priority': 1
            },
            'AYUSHMAN_BHARAT': {
                'name': 'Ayushman Bharat (PM-JAY)',
                'eligibility': {
                    'income_max': 200000,
                    'family_coverage': True
                },
                'benefit': 'Health insurance up to Rs. 5 lakh',
                'priority': 1
            },
            'UJJWALA': {
                'name': 'Pradhan Mantri Ujjwala Yojana',
                'eligibility': {
                    'income_max': 150000,
                    'gender': 'female',
                    'bpl_card': False  # Not strictly required
                },
                'benefit': 'Free LPG connection',
                'priority': 2
            },
            'SUKANYA': {
                'name': 'Sukanya Samriddhi Yojana',
                'eligibility': {
                    'age_max': 10,
                    'gender': 'female',
                    'guardian_required': True
                },
                'benefit': 'Savings scheme for girl child education',
                'priority': 1
            },
            'MUDRA_LOAN': {
                'name': 'Pradhan Mantri MUDRA Yojana',
                'eligibility': {
                    'business_owner': True,
                    'loan_upto': 1000000
                },
                'benefit': 'Loans up to Rs. 10 lakh for small businesses',
                'priority': 2
            },
            'APY': {
                'name': 'Atal Pension Yojana',
                'eligibility': {
                    'age_min': 18,
                    'age_max': 40,
                    'income_max': 300000
                },
                'benefit': 'Pension scheme',
                'priority': 2
            },
            'PMAY': {
                'name': 'Pradhan Mantri Awas Yojana',
                'eligibility': {
                    'income_max': 300000,
                    'no_pucca_house': True
                },
                'benefit': 'Housing subsidy',
                'priority': 1
            },
            'BPL_RATION': {
                'name': 'BPL Ration Card Scheme',
                'eligibility': {
                    'income_max': 150000,
                    'family_based': True
                },
                'benefit': 'Subsidized food grains',
                'priority': 1
            },
            'SCHOLARSHIP_SC_ST': {
                'name': 'Post-Matric Scholarship for SC/ST',
                'eligibility': {
                    'category': ['SC', 'ST'],
                    'student': True,
                    'income_max': 250000
                },
                'benefit': 'Education scholarship',
                'priority': 1
            },
            'PMSBY': {
                'name': 'Pradhan Mantri Suraksha Bima Yojana',
                'eligibility': {
                    'age_min': 18,
                    'age_max': 70,
                    'bank_account': True
                },
                'benefit': 'Accident insurance Rs. 2 lakh',
                'priority': 2
            }
        }
    return jsonify({'schemes': schemes})

@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({'status': 'healthy', 'active_sessions': len(agent_sessions)})


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)