from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import JSON

class Base(DeclarativeBase):
    pass

db = SQLAlchemy(model_class=Base)

class Prediction(db.Model):
    __tablename__ = 'predictions'
    
    id = db.Column(db.Integer, primary_key=True)
    fixture_id = db.Column(db.Integer, unique=True, nullable=False, index=True)
    sport = db.Column(db.String(50), nullable=False, index=True)
    league = db.Column(db.String(200), nullable=False)
    country = db.Column(db.String(100), nullable=False)
    home_team = db.Column(db.String(200), nullable=False)
    away_team = db.Column(db.String(200), nullable=False)
    match_date = db.Column(db.String(20), nullable=False, index=True)
    match_time = db.Column(db.String(10), nullable=False)
    venue = db.Column(db.String(300))
    prediction = db.Column(db.String(200))
    prediction_code = db.Column(db.String(100))
    odds = db.Column(JSON)
    main_odd = db.Column(db.Float)
    probability = db.Column(db.Integer)
    confidence = db.Column(db.String(20))
    analysis = db.Column(JSON)
    stats = db.Column(JSON)
    highlight = db.Column(db.Boolean, default=False)
    ai_provider = db.Column(db.String(20), default='fallback')
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.fixture_id,
            'sport': self.sport,
            'league': self.league,
            'country': self.country,
            'homeTeam': self.home_team,
            'awayTeam': self.away_team,
            'date': self.match_date,
            'time': self.match_time,
            'venue': self.venue,
            'prediction': self.prediction,
            'predictionCode': self.prediction_code,
            'odds': self.odds,
            'mainOdd': self.main_odd,
            'probability': self.probability,
            'confidence': self.confidence,
            'analysis': self.analysis,
            'stats': self.stats,
            'highlight': self.highlight
        }

class APIUsage(db.Model):
    __tablename__ = 'api_usage'
    
    id = db.Column(db.Integer, primary_key=True)
    provider = db.Column(db.String(50), nullable=False, index=True)
    endpoint = db.Column(db.String(100))
    status_code = db.Column(db.Integer)
    error_message = db.Column(db.Text)
    requests_count = db.Column(db.Integer, default=1)
    last_error_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    
    @classmethod
    def log_usage(cls, provider, endpoint='prediction', status_code=200, error_message=None):
        usage = cls(
            provider=provider,
            endpoint=endpoint,
            status_code=status_code,
            error_message=error_message,
            last_error_at=datetime.utcnow() if error_message else None
        )
        db.session.add(usage)
        db.session.commit()
