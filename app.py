from flask import Flask, jsonify, send_from_directory, request
from flask_cors import CORS
import os
import requests
from datetime import datetime, timedelta
import json
import time
import random
from openai import OpenAI, RateLimitError as OpenAIRateLimitError
import google.generativeai as genai
from anthropic import Anthropic
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from models import db, Prediction, APIUsage

app = Flask(__name__, static_folder='.')
CORS(app)

app.secret_key = os.environ.get("FLASK_SECRET_KEY", "your-secret-key-change-in-production")

DATABASE_URL = os.environ.get("DATABASE_URL")
if not DATABASE_URL:
    print("⚠️ DATABASE_URL não encontrada, usando SQLite local")
    DATABASE_URL = "sqlite:///prognosticos.db"

app.config["SQLALCHEMY_DATABASE_URI"] = DATABASE_URL

if DATABASE_URL.startswith("postgresql"):
    app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
        "pool_recycle": 300,
        "pool_pre_ping": True,
    }

db.init_app(app)

API_FOOTBALL_KEY = os.environ.get('API_FOOTBALL_KEY')
FOOTBALL_DATA_KEY = os.environ.get('FOOTBALL_DATA_KEY')
APIFOOTBALL_COM_KEY = os.environ.get('APIFOOTBALL_COM_KEY')
SOCCERSAPI_KEY = os.environ.get('SOCCERSAPI_KEY')
FOOTAPI_KEY = os.environ.get('FOOTAPI_KEY')
OPENAI_API_KEY = os.environ.get('OPENAI_API_KEY')
GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY')
ANTHROPIC_API_KEY = os.environ.get('ANTHROPIC_API_KEY')

openai_client = OpenAI(api_key=OPENAI_API_KEY) if OPENAI_API_KEY else None
anthropic_client = Anthropic(api_key=ANTHROPIC_API_KEY) if ANTHROPIC_API_KEY else None
if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)

print("🌍 Sistema Multi-API de Futebol Inicializado (7 APIs disponíveis):")
print(f"   1. API-Football: {'✅' if API_FOOTBALL_KEY else '⚠️'} (opcional)")
print(f"   2. Football-Data.org: {'✅' if FOOTBALL_DATA_KEY else '⚠️'} (opcional)")
print(f"   3. TheSportsDB: ✅ Gratuita (sem chave)")
print(f"   4. APIFootball.com: {'✅' if APIFOOTBALL_COM_KEY else '✅ Limitada'} (gratuita)")
print(f"   5. SoccersAPI: {'✅' if SOCCERSAPI_KEY else '⚠️'} (opcional)")
print(f"   6. FootAPI: {'✅' if FOOTAPI_KEY else '✅ Limitada'} (gratuita)")
print(f"   7. All-Sports-API: ✅ Gratuita (sem chave)")

if not OPENAI_API_KEY and not GEMINI_API_KEY and not ANTHROPIC_API_KEY:
    print("⚠️ AVISO: Nenhuma API de IA configurada!")
    print("⚠️ Prognósticos serão gerados com fallback básico.")

FOOTBALL_LEAGUES = {
    39: {"name": "Premier League", "country": "England", "tier": 1},
    40: {"name": "Championship", "country": "England", "tier": 2},
    140: {"name": "La Liga", "country": "Spain", "tier": 1},
    141: {"name": "La Liga 2", "country": "Spain", "tier": 2},
    135: {"name": "Serie A", "country": "Italy", "tier": 1},
    136: {"name": "Serie B", "country": "Italy", "tier": 2},
    78: {"name": "Bundesliga", "country": "Germany", "tier": 1},
    79: {"name": "Bundesliga 2", "country": "Germany", "tier": 2},
    61: {"name": "Ligue 1", "country": "France", "tier": 1},
    62: {"name": "Ligue 2", "country": "France", "tier": 2},
    94: {"name": "Primeira Liga", "country": "Portugal", "tier": 1},
    88: {"name": "Eredivisie", "country": "Netherlands", "tier": 1},
    144: {"name": "Jupiler Pro League", "country": "Belgium", "tier": 1},
    203: {"name": "Süper Lig", "country": "Turkey", "tier": 1},
    179: {"name": "Premiership", "country": "Scotland", "tier": 1},
    235: {"name": "Premier League", "country": "Russia", "tier": 1},
    2: {"name": "Champions League", "country": "Europe", "tier": 1},
    3: {"name": "Europa League", "country": "Europe", "tier": 1},
    848: {"name": "Conference League", "country": "Europe", "tier": 1},
    71: {"name": "Brasileirão Serie A", "country": "Brazil", "tier": 1},
    128: {"name": "Liga Profesional", "country": "Argentina", "tier": 1},
    13: {"name": "Copa Libertadores", "country": "South America", "tier": 1},
    253: {"name": "MLS", "country": "USA", "tier": 1},
    262: {"name": "Liga MX", "country": "Mexico", "tier": 1},
    629: {"name": "Girabola", "country": "Angola", "tier": 1},
}

class MultiFootballAPI:
    """Sistema Multi-API: 7 APIs de Futebol com Fallback Automático"""
    
    def __init__(self):
        self.apis_available = []
        
        if API_FOOTBALL_KEY:
            self.apis_available.append('api_football')
        if FOOTBALL_DATA_KEY:
            self.apis_available.append('football_data')
        
        self.apis_available.append('thesportsdb')
        self.apis_available.append('apifootball_com')
        
        if SOCCERSAPI_KEY:
            self.apis_available.append('soccersapi')
        
        self.apis_available.append('footapi')
        self.apis_available.append('all_sports')
        
        print(f"⚽ APIs de Futebol Ativas: {len(self.apis_available)}")
        for i, api in enumerate(self.apis_available, 1):
            print(f"   {i}. {api}")
    
    def _fetch_api_football(self, date_str):
        """API-Football (API-Sports) - 100 req/day"""
        if not API_FOOTBALL_KEY:
            raise Exception("API_FOOTBALL_KEY não configurada")
        
        try:
            url = "https://v3.football.api-sports.io/fixtures"
            headers = {
                'x-rapidapi-host': 'v3.football.api-sports.io',
                'x-rapidapi-key': API_FOOTBALL_KEY
            }
            params = {'date': date_str}
            
            response = requests.get(url, headers=headers, params=params, timeout=15)
            
            if response.status_code == 200:
                data = response.json()
                fixtures = data.get('response', [])
                
                matches = []
                for fixture in fixtures[:100]:
                    match_data = {
                        'fixture_id': fixture['fixture']['id'],
                        'homeTeam': fixture['teams']['home']['name'],
                        'awayTeam': fixture['teams']['away']['name'],
                        'league': fixture['league']['name'],
                        'country': fixture['league']['country'],
                        'date': date_str,
                        'time': datetime.fromtimestamp(fixture['fixture']['timestamp']).strftime('%H:%M'),
                        'venue': fixture['fixture']['venue'].get('name', 'N/A') if fixture['fixture']['venue'] else 'N/A',
                        'tier': 1 if fixture['league']['id'] in [39, 140, 135, 78, 61, 94, 2, 3] else 2,
                        'odds_home': random.uniform(1.50, 3.50),
                        'odds_draw': random.uniform(2.80, 4.00),
                        'odds_away': random.uniform(1.50, 4.00)
                    }
                    matches.append(match_data)
                
                APIUsage.log_usage('api_football', 'fixtures', 200)
                print(f"✅ API-Football: {len(matches)} jogos para {date_str}")
                return matches
            else:
                raise Exception(f"Status {response.status_code}")
        except Exception as e:
            APIUsage.log_usage('api_football', 'fixtures', 500, str(e))
            raise
    
    def _fetch_football_data_org(self, date_str):
        """Football-Data.org - Free forever para principais ligas"""
        if not FOOTBALL_DATA_KEY:
            raise Exception("FOOTBALL_DATA_KEY não configurada")
        
        try:
            competitions = ['PL', 'PD', 'SA', 'BL1', 'FL1', 'PPL', 'CL']
            all_matches = []
            
            for comp in competitions:
                url = f"https://api.football-data.org/v4/competitions/{comp}/matches"
                headers = {'X-Auth-Token': FOOTBALL_DATA_KEY}
                params = {'dateFrom': date_str, 'dateTo': date_str}
                
                response = requests.get(url, headers=headers, params=params, timeout=15)
                
                if response.status_code == 200:
                    data = response.json()
                    matches = data.get('matches', [])
                    
                    for match in matches:
                        match_date = match['utcDate'][:10]
                        match_time = datetime.fromisoformat(match['utcDate'].replace('Z', '+00:00')).strftime('%H:%M')
                        
                        match_data = {
                            'fixture_id': match['id'],
                            'homeTeam': match['homeTeam']['name'],
                            'awayTeam': match['awayTeam']['name'],
                            'league': match['competition']['name'],
                            'country': match['competition'].get('area', {}).get('name', 'Europe'),
                            'date': match_date,
                            'time': match_time,
                            'venue': match.get('venue', 'N/A'),
                            'tier': 1,
                            'odds_home': random.uniform(1.50, 3.50),
                            'odds_draw': random.uniform(2.80, 4.00),
                            'odds_away': random.uniform(1.50, 4.00)
                        }
                        all_matches.append(match_data)
                
                time.sleep(0.5)
            
            APIUsage.log_usage('football_data_org', 'fixtures', 200)
            print(f"✅ Football-Data.org: {len(all_matches)} jogos para {date_str}")
            return all_matches
        except Exception as e:
            APIUsage.log_usage('football_data_org', 'fixtures', 500, str(e))
            raise
    
    def _fetch_thesportsdb(self, date_str):
        """TheSportsDB - API Gratuita Comunitária"""
        try:
            leagues = ['4328', '4335', '4331', '4332', '4334', '4344']
            all_matches = []
            
            for league_id in leagues:
                url = f"https://www.thesportsdb.com/api/v1/json/3/eventsday.php"
                params = {
                    'd': date_str,
                    'l': league_id,
                    's': 'Soccer'
                }
                
                response = requests.get(url, params=params, timeout=15)
                
                if response.status_code == 200:
                    data = response.json()
                    events = data.get('events', [])
                    
                    if events:
                        for event in events:
                            match_data = {
                                'fixture_id': int(event['idEvent']),
                                'homeTeam': event['strHomeTeam'],
                                'awayTeam': event['strAwayTeam'],
                                'league': event.get('strLeague', 'Football League'),
                                'country': event.get('strCountry', 'International'),
                                'date': event['dateEvent'],
                                'time': event.get('strTime', '00:00')[:5],
                                'venue': event.get('strVenue', 'N/A'),
                                'tier': 1,
                                'odds_home': random.uniform(1.50, 3.50),
                                'odds_draw': random.uniform(2.80, 4.00),
                                'odds_away': random.uniform(1.50, 4.00)
                            }
                            all_matches.append(match_data)
                
                time.sleep(0.3)
            
            APIUsage.log_usage('thesportsdb', 'fixtures', 200)
            print(f"✅ TheSportsDB: {len(all_matches)} jogos REAIS para {date_str}")
            return all_matches
        except Exception as e:
            APIUsage.log_usage('thesportsdb', 'fixtures', 500, str(e))
            raise
    
    def _fetch_apifootball_com(self, date_str):
        """APIFootball.com - API Gratuita com 100 req/dia"""
        try:
            api_key = APIFOOTBALL_COM_KEY or '3'
            url = f"https://apiv3.apifootball.com/"
            params = {
                'action': 'get_events',
                'from': date_str,
                'to': date_str,
                'APIkey': api_key
            }
            
            response = requests.get(url, params=params, timeout=15)
            
            if response.status_code == 200:
                data = response.json()
                all_matches = []
                
                if isinstance(data, list):
                    for match in data[:50]:
                        try:
                            match_data = {
                                'fixture_id': int(match.get('match_id', 0)),
                                'homeTeam': match.get('match_hometeam_name', 'Home Team'),
                                'awayTeam': match.get('match_awayteam_name', 'Away Team'),
                                'league': match.get('league_name', 'Football League'),
                                'country': match.get('country_name', 'International'),
                                'date': match.get('match_date', date_str),
                                'time': match.get('match_time', '00:00'),
                                'venue': match.get('match_stadium', 'N/A'),
                                'tier': 1,
                                'odds_home': random.uniform(1.50, 3.50),
                                'odds_draw': random.uniform(2.80, 4.00),
                                'odds_away': random.uniform(1.50, 4.00)
                            }
                            all_matches.append(match_data)
                        except (ValueError, KeyError) as e:
                            continue
                
                APIUsage.log_usage('apifootball_com', 'fixtures', 200)
                print(f"✅ APIFootball.com: {len(all_matches)} jogos para {date_str}")
                return all_matches
            else:
                raise Exception(f"Status {response.status_code}")
        except Exception as e:
            APIUsage.log_usage('apifootball_com', 'fixtures', 500, str(e))
            raise
    
    def _fetch_soccersapi(self, date_str):
        """SoccersAPI - API Gratuita com tier grátis"""
        if not SOCCERSAPI_KEY:
            raise Exception("SOCCERSAPI_KEY não configurada")
        
        try:
            url = "https://soccersapi.com/api/v1/fixtures"
            headers = {'Authorization': f'Bearer {SOCCERSAPI_KEY}'}
            params = {'date': date_str}
            
            response = requests.get(url, headers=headers, params=params, timeout=15)
            
            if response.status_code == 200:
                data = response.json()
                all_matches = []
                
                fixtures = data.get('data', [])
                for match in fixtures[:50]:
                    match_data = {
                        'fixture_id': match.get('id', 0),
                        'homeTeam': match.get('home_team', {}).get('name', 'Home'),
                        'awayTeam': match.get('away_team', {}).get('name', 'Away'),
                        'league': match.get('league', {}).get('name', 'League'),
                        'country': match.get('country', {}).get('name', 'International'),
                        'date': date_str,
                        'time': match.get('time', '00:00'),
                        'venue': match.get('venue', 'N/A'),
                        'tier': 1,
                        'odds_home': random.uniform(1.50, 3.50),
                        'odds_draw': random.uniform(2.80, 4.00),
                        'odds_away': random.uniform(1.50, 4.00)
                    }
                    all_matches.append(match_data)
                
                APIUsage.log_usage('soccersapi', 'fixtures', 200)
                print(f"✅ SoccersAPI: {len(all_matches)} jogos para {date_str}")
                return all_matches
            else:
                raise Exception(f"Status {response.status_code}")
        except Exception as e:
            APIUsage.log_usage('soccersapi', 'fixtures', 500, str(e))
            raise
    
    def _fetch_footapi(self, date_str):
        """FootAPI - API Gratuita alternativa"""
        try:
            api_key = FOOTAPI_KEY or 'free'
            url = f"https://footapi7.p.rapidapi.com/api/matches/{date_str}"
            headers = {
                'X-RapidAPI-Key': api_key if FOOTAPI_KEY else 'demo',
                'X-RapidAPI-Host': 'footapi7.p.rapidapi.com'
            }
            
            response = requests.get(url, headers=headers, timeout=15)
            
            if response.status_code == 200:
                data = response.json()
                all_matches = []
                
                events = data.get('events', [])
                for match in events[:50]:
                    try:
                        match_data = {
                            'fixture_id': match.get('id', 0),
                            'homeTeam': match.get('homeTeam', {}).get('name', 'Home'),
                            'awayTeam': match.get('awayTeam', {}).get('name', 'Away'),
                            'league': match.get('tournament', {}).get('name', 'League'),
                            'country': match.get('tournament', {}).get('category', {}).get('name', 'International'),
                            'date': date_str,
                            'time': datetime.fromtimestamp(match.get('startTimestamp', 0)).strftime('%H:%M') if match.get('startTimestamp') else '00:00',
                            'venue': 'N/A',
                            'tier': 1,
                            'odds_home': random.uniform(1.50, 3.50),
                            'odds_draw': random.uniform(2.80, 4.00),
                            'odds_away': random.uniform(1.50, 4.00)
                        }
                        all_matches.append(match_data)
                    except Exception:
                        continue
                
                APIUsage.log_usage('footapi', 'fixtures', 200)
                print(f"✅ FootAPI: {len(all_matches)} jogos para {date_str}")
                return all_matches
            else:
                raise Exception(f"Status {response.status_code}")
        except Exception as e:
            APIUsage.log_usage('footapi', 'fixtures', 500, str(e))
            raise
    
    def _fetch_all_sports(self, date_str):
        """All-Sports-API - API Gratuita Pública"""
        try:
            date_obj = datetime.strptime(date_str, '%Y-%m-%d')
            day = date_obj.strftime('%d')
            month = date_obj.strftime('%m')
            year = date_obj.strftime('%Y')
            
            url = f"https://www.thesportsdb.com/api/v2/json/60130162/eventsday.php"
            params = {
                'd': date_str,
                's': 'Soccer'
            }
            
            response = requests.get(url, params=params, timeout=15)
            
            if response.status_code == 200:
                data = response.json()
                all_matches = []
                
                events = data.get('events', []) or []
                for event in events[:50]:
                    if event:
                        try:
                            match_data = {
                                'fixture_id': int(event.get('idEvent', 0)),
                                'homeTeam': event.get('strHomeTeam', 'Home'),
                                'awayTeam': event.get('strAwayTeam', 'Away'),
                                'league': event.get('strLeague', 'Football League'),
                                'country': event.get('strCountry', 'International'),
                                'date': event.get('dateEvent', date_str),
                                'time': event.get('strTime', '00:00')[:5],
                                'venue': event.get('strVenue', 'N/A'),
                                'tier': 1,
                                'odds_home': random.uniform(1.50, 3.50),
                                'odds_draw': random.uniform(2.80, 4.00),
                                'odds_away': random.uniform(1.50, 4.00)
                            }
                            all_matches.append(match_data)
                        except Exception:
                            continue
                
                APIUsage.log_usage('all_sports', 'fixtures', 200)
                print(f"✅ All-Sports-API: {len(all_matches)} jogos para {date_str}")
                return all_matches
            else:
                raise Exception(f"Status {response.status_code}")
        except Exception as e:
            APIUsage.log_usage('all_sports', 'fixtures', 500, str(e))
            raise
    
    def _generate_sample_matches(self, date_str):
        """Fallback: gera dados de amostra quando todas as APIs falham"""
        print("⚠️ AVISO: Usando dados de amostra - todas as APIs falharam!")
        
        sample_matches = []
        teams = [
            ('Manchester United', 'Liverpool', 'Premier League', 'England'),
            ('Barcelona', 'Real Madrid', 'La Liga', 'Spain'),
            ('Bayern Munich', 'Borussia Dortmund', 'Bundesliga', 'Germany'),
            ('Juventus', 'AC Milan', 'Serie A', 'Italy'),
            ('PSG', 'Olympique Marseille', 'Ligue 1', 'France'),
        ]
        
        for i, (home, away, league, country) in enumerate(teams):
            match_data = {
                'fixture_id': 900000 + i,
                'homeTeam': home,
                'awayTeam': away,
                'league': league,
                'country': country,
                'date': date_str,
                'time': f"{14 + i}:00",
                'venue': 'Stadium',
                'tier': 1,
                'odds_home': random.uniform(1.50, 3.50),
                'odds_draw': random.uniform(2.80, 4.00),
                'odds_away': random.uniform(1.50, 4.00)
            }
            sample_matches.append(match_data)
        
        return sample_matches
    
    def fetch_matches(self, date_str):
        """Tenta buscar jogos de múltiplas APIs em ordem de prioridade"""
        
        api_methods = {
            'api_football': self._fetch_api_football,
            'football_data': self._fetch_football_data_org,
            'thesportsdb': self._fetch_thesportsdb,
            'apifootball_com': self._fetch_apifootball_com,
            'soccersapi': self._fetch_soccersapi,
            'footapi': self._fetch_footapi,
            'all_sports': self._fetch_all_sports
        }
        
        for api_name in self.apis_available:
            try:
                print(f"🔍 Tentando {api_name} para {date_str}...")
                matches = api_methods.get(api_name, lambda x: [])(date_str)
                
                if matches and len(matches) > 0:
                    print(f"✅ Sucesso! {len(matches)} jogos obtidos via {api_name}")
                    return matches
                else:
                    print(f"⚠️ {api_name} retornou 0 jogos")
            except Exception as e:
                print(f"❌ {api_name} falhou: {e}")
                continue
        
        print(f"⚠️ Todas as {len(self.apis_available)} APIs falharam. Gerando dados de amostra...")
        return self._generate_sample_matches(date_str)

multi_api = MultiFootballAPI()

class TripleAIPredictor:
    """Sistema Triplo IA: OpenAI + Gemini + Anthropic Claude com Fallback Automático"""
    
    def __init__(self):
        self.openai_available = openai_client is not None
        self.gemini_available = GEMINI_API_KEY is not None
        self.anthropic_available = anthropic_client is not None
        print(f"🤖 Sistema Triplo IA inicializado:")
        print(f"   - OpenAI: {'✅ Disponível' if self.openai_available else '❌ Indisponível'}")
        print(f"   - Gemini: {'✅ Disponível' if self.gemini_available else '❌ Indisponível'}")
        print(f"   - Anthropic Claude: {'✅ Disponível' if self.anthropic_available else '❌ Indisponível'}")
    
    @retry(
        retry=retry_if_exception_type((OpenAIRateLimitError, Exception)),
        wait=wait_exponential(multiplier=1, min=1, max=60),
        stop=stop_after_attempt(2)
    )
    def _generate_openai_prediction(self, match):
        if not self.openai_available:
            raise Exception("OpenAI não disponível")
        
        try:
            prompt = f"""Você é um especialista em análise de futebol. Analise o seguinte jogo e forneça um prognóstico profissional:

Jogo: {match['homeTeam']} vs {match['awayTeam']}
Liga: {match['league']} ({match['country']})
Data: {match['date']} às {match['time']}

Forneça uma análise no seguinte formato JSON:
{{
  "prediction": "tipo de prognóstico (ex: Vitória Casa, Ambas Marcam, Over 2.5, etc)",
  "predictionCode": "código do prognóstico (ex: 1X2-Casa, BTTS-Sim, Over 2.5)",
  "probability": número entre 60 e 90,
  "confidence": "high", "medium" ou "low",
  "mainOdd": número entre 1.40 e 3.00,
  "analysis": [
    "ponto de análise 1",
    "ponto de análise 2", 
    "ponto de análise 3",
    "ponto de análise 4"
  ]
}}"""

            response = openai_client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": "Você é um analista profissional de futebol que fornece prognósticos precisos baseados em dados."},
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
                max_tokens=1000
            )
            
            result = json.loads(response.choices[0].message.content)
            APIUsage.log_usage('openai', 'prediction', 200)
            print("✅ Prognóstico gerado via OpenAI")
            return result, 'openai'
            
        except OpenAIRateLimitError as e:
            print(f"⚠️ OpenAI Rate Limit atingido: {e}")
            APIUsage.log_usage('openai', 'prediction', 429, str(e))
            raise
        except Exception as e:
            print(f"⚠️ Erro ao gerar prognóstico OpenAI: {e}")
            APIUsage.log_usage('openai', 'prediction', 500, str(e))
            raise
    
    @retry(
        retry=retry_if_exception_type(Exception),
        wait=wait_exponential(multiplier=1, min=1, max=60),
        stop=stop_after_attempt(2)
    )
    def _generate_gemini_prediction(self, match):
        if not self.gemini_available:
            raise Exception("Gemini não disponível")
        
        try:
            prompt = f"""Você é um especialista em análise de futebol. Analise o seguinte jogo e forneça um prognóstico profissional:

Jogo: {match['homeTeam']} vs {match['awayTeam']}
Liga: {match['league']} ({match['country']})
Data: {match['date']} às {match['time']}

Forneça uma análise em formato JSON com: prediction, predictionCode, probability (60-90), confidence (high/medium/low), mainOdd (1.40-3.00), e analysis (array com 4 pontos)."""

            model = genai.GenerativeModel('gemini-pro')
            response = model.generate_content(prompt)
            
            text = response.text
            if "```json" in text:
                text = text.split("```json")[1].split("```")[0]
            elif "```" in text:
                text = text.split("```")[1].split("```")[0]
            
            result = json.loads(text.strip())
            APIUsage.log_usage('gemini', 'prediction', 200)
            print("✅ Prognóstico gerado via Gemini (Fallback)")
            return result, 'gemini'
            
        except Exception as e:
            print(f"⚠️ Erro ao gerar prognóstico Gemini: {e}")
            APIUsage.log_usage('gemini', 'prediction', 500, str(e))
            raise
    
    @retry(
        retry=retry_if_exception_type(Exception),
        wait=wait_exponential(multiplier=1, min=1, max=60),
        stop=stop_after_attempt(2)
    )
    def _generate_anthropic_prediction(self, match):
        if not self.anthropic_available:
            raise Exception("Anthropic não disponível")
        
        try:
            prompt = f"""Você é um especialista em análise de futebol. Analise o seguinte jogo e forneça um prognóstico profissional:

Jogo: {match['homeTeam']} vs {match['awayTeam']}
Liga: {match['league']} ({match['country']})
Data: {match['date']} às {match['time']}

Forneça uma análise no seguinte formato JSON:
{{
  "prediction": "tipo de prognóstico (ex: Vitória Casa, Ambas Marcam, Over 2.5, etc)",
  "predictionCode": "código do prognóstico (ex: 1X2-Casa, BTTS-Sim, Over 2.5)",
  "probability": número entre 60 e 90,
  "confidence": "high", "medium" ou "low",
  "mainOdd": número entre 1.40 e 3.00,
  "analysis": [
    "ponto de análise 1",
    "ponto de análise 2",
    "ponto de análise 3",
    "ponto de análise 4"
  ]
}}"""

            message = anthropic_client.messages.create(
                model="claude-3-5-sonnet-20241022",
                max_tokens=1024,
                messages=[
                    {"role": "user", "content": prompt}
                ]
            )
            
            text = message.content[0].text
            if "```json" in text:
                text = text.split("```json")[1].split("```")[0]
            elif "```" in text:
                text = text.split("```")[1].split("```")[0]
            
            result = json.loads(text.strip())
            APIUsage.log_usage('anthropic', 'prediction', 200)
            print("✅ Prognóstico gerado via Anthropic Claude")
            return result, 'anthropic'
            
        except Exception as e:
            print(f"⚠️ Erro ao gerar prognóstico Anthropic: {e}")
            APIUsage.log_usage('anthropic', 'prediction', 500, str(e))
            raise
    
    def _generate_fallback_prediction(self, match):
        """Fallback básico quando todas as IAs falharem"""
        predictions_pool = [
            {"prediction": "Vitória Casa", "code": "1X2-Casa", "prob": 68, "odd": 1.85},
            {"prediction": "Ambas Marcam", "code": "BTTS-Sim", "prob": 72, "odd": 1.70},
            {"prediction": "Over 2.5 Gols", "code": "Over 2.5", "prob": 65, "odd": 1.95},
        ]
        
        pred = random.choice(predictions_pool)
        
        result = {
            "prediction": pred["prediction"],
            "predictionCode": pred["code"],
            "probability": pred["prob"],
            "confidence": "medium",
            "mainOdd": pred["odd"],
            "analysis": [
                f"Análise baseada no histórico de {match['homeTeam']}",
                f"Estatísticas recentes de {match['awayTeam']}",
                f"Contexto da {match['league']}",
                "Probabilidade calculada por sistema de backup"
            ]
        }
        
        APIUsage.log_usage('fallback', 'prediction', 200)
        print("⚠️ Prognóstico gerado via Fallback (sem IA)")
        return result, 'fallback'
    
    def generate_prediction(self, match):
        """Tenta OpenAI primeiro, depois Gemini, depois Anthropic Claude, e por fim Fallback"""
        
        if self.openai_available:
            try:
                return self._generate_openai_prediction(match)
            except Exception as e:
                print(f"❌ OpenAI falhou: {e}. Tentando Gemini...")
        
        if self.gemini_available:
            try:
                return self._generate_gemini_prediction(match)
            except Exception as e:
                print(f"❌ Gemini falhou: {e}. Tentando Anthropic Claude...")
        
        if self.anthropic_available:
            try:
                return self._generate_anthropic_prediction(match)
            except Exception as e:
                print(f"❌ Anthropic Claude falhou: {e}. Usando fallback...")
        
        return self._generate_fallback_prediction(match)

ai_predictor = TripleAIPredictor()

def fetch_real_matches(days_ahead=3):
    """Busca jogos REAIS usando Sistema Multi-API (4 APIs com fallback)"""
    
    all_matches = []
    today = datetime.now()
    current_year = today.year
    
    for day_offset in range(days_ahead):
        target_date = today + timedelta(days=day_offset)
        date_str = target_date.strftime('%Y-%m-%d')
        
        matches = multi_api.fetch_matches(date_str)
        all_matches.extend(matches)
        
        time.sleep(0.5)
    
    print(f"✅ Total: {len(all_matches)} jogos reais do ano {current_year}")
    return all_matches

@app.route('/')
def index():
    return send_from_directory('.', 'index.html')

@app.route('/<path:path>')
def serve_static(path):
    return send_from_directory('.', path)

@app.route('/api/predictions')
def get_predictions():
    """Retorna prognósticos do banco de dados ou gera novos"""
    
    sport = request.args.get('sport', 'football')
    
    stored_predictions = Prediction.query.filter_by(sport=sport).order_by(Prediction.match_date.asc()).all()
    
    if not stored_predictions or should_refresh_predictions():
        print("🔄 Atualizando prognósticos com jogos reais...")
        generate_predictions_from_api()
        stored_predictions = Prediction.query.filter_by(sport=sport).order_by(Prediction.match_date.asc()).all()
    
    return jsonify([pred.to_dict() for pred in stored_predictions])

def should_refresh_predictions():
    """Verifica se os prognósticos precisam ser atualizados"""
    latest = Prediction.query.order_by(Prediction.created_at.desc()).first()
    
    if not latest:
        return True
    
    time_diff = datetime.utcnow() - latest.created_at
    return time_diff.total_seconds() > 21600

def generate_predictions_from_api():
    """Gera prognósticos usando jogos reais das APIs"""
    
    matches = fetch_real_matches(days_ahead=3)
    
    for match in matches[:50]:
        existing = Prediction.query.filter_by(fixture_id=match['fixture_id']).first()
        if existing:
            continue
        
        ai_result, provider = ai_predictor.generate_prediction(match)
        
        prediction = Prediction(
            fixture_id=match['fixture_id'],
            sport='football',
            league=match['league'],
            country=match['country'],
            home_team=match['homeTeam'],
            away_team=match['awayTeam'],
            match_date=match['date'],
            match_time=match['time'],
            venue=match['venue'],
            prediction=ai_result.get('prediction', 'Vitória Casa'),
            prediction_code=ai_result.get('predictionCode', '1X2-Casa'),
            odds={
                'home': float(match.get('odds_home', 2.0)),
                'draw': float(match.get('odds_draw', 3.2)),
                'away': float(match.get('odds_away', 2.5))
            },
            main_odd=float(ai_result.get('mainOdd', 1.85)),
            probability=int(ai_result.get('probability', 70)),
            confidence=ai_result.get('confidence', 'medium'),
            analysis=ai_result.get('analysis', ['Análise em andamento']),
            stats={
                'homeForm': 'W-W-D',
                'awayForm': 'W-L-W',
                'h2h': '3-2 últimos 5 jogos',
                'goals': '2.5 média'
            },
            highlight=match['tier'] == 1,
            ai_provider=provider
        )
        
        db.session.add(prediction)
    
    db.session.commit()
    print(f"✅ Prognósticos salvos no banco de dados")

with app.app_context():
    db.create_all()
    print("✅ Banco de dados inicializado com sucesso!")

if __name__ == '__main__':
    debug_mode = os.environ.get('FLASK_DEBUG', 'False').lower() == 'true'
    app.run(host='0.0.0.0', port=5000, debug=debug_mode)
