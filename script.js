let predictions = [];
let currentFilter = 'hoje';
let currentSport = 'football';
let isLoading = true;

function toggleSidebar() {
    const sidebar = document.getElementById('sidebar');
    const overlay = document.getElementById('sidebarOverlay');
    sidebar.classList.toggle('active');
    overlay.classList.toggle('active');
}

function showBettingHouses() {
    document.getElementById('bettingModal').classList.add('show');
    toggleSidebar();
}

function showAboutSection() {
    document.getElementById('aboutModal').classList.add('show');
    toggleSidebar();
}

function showDownloadApp() {
    document.getElementById('downloadAppModal').classList.add('show');
    toggleSidebar();
}

function closeModal(modalId) {
    document.getElementById(modalId).classList.remove('show');
}

function filterBySport(sport) {
    currentSport = sport;
    
    document.querySelectorAll('.sport-btn').forEach(btn => {
        btn.classList.remove('active');
    });
    document.querySelector(`[data-sport="${sport}"]`).classList.add('active');
    
    loadPredictions(sport);
    toggleSidebar();
    
    updatePageTitles(sport);
}

function updatePageTitles(sport) {
    const sportNames = {
        'all': 'Todos os Desportos',
        'football': 'Futebol',
        'basketball': 'Basquetebol'
    };
    
    const sportIcons = {
        'all': '',
        'football': '⚽',
        'basketball': '🏀'
    };
    
    const sportName = sportNames[sport] || 'Futebol';
    const sportIcon = sportIcons[sport] || '⚽';
    
    const heroTitle = document.querySelector('.hero-banner h1');
    if (heroTitle) {
        if (sport === 'all') {
            heroTitle.innerHTML = `<span data-i18n="heroTitle">Prognósticos Desportivos com IA</span>`;
        } else {
            heroTitle.innerHTML = `${sportIcon} <span>Prognósticos de ${sportName} com IA</span>`;
        }
    }
    
    const sectionTitles = document.querySelectorAll('.section-title');
    sectionTitles.forEach(title => {
        if (title.querySelector('[data-i18n="highlightsTitle"]')) {
            title.innerHTML = `<i class="fas fa-star"></i> ${sportIcon} <span data-i18n="highlightsTitle">Destaques de ${sportName} Hoje</span>`;
        }
        if (title.querySelector('[data-i18n="mainLeaguesTitle"]')) {
            title.innerHTML = `<i class="fas fa-crown"></i> ${sportIcon} <span data-i18n="mainLeaguesTitle">Principais Ligas de ${sportName}</span>`;
        }
        if (title.querySelector('[data-i18n="allPredictionsTitle"]')) {
            title.innerHTML = `<i class="fas fa-list"></i> ${sportIcon} <span data-i18n="allPredictionsTitle">Todos os Prognósticos de ${sportName}</span>`;
        }
    });
}

function toggleLanguageMenu() {
    const dropdown = document.getElementById('langDropdown');
    dropdown.classList.toggle('show');
}

window.onclick = function(event) {
    if (!event.target.matches('.lang-btn-main') && !event.target.closest('.language-dropdown')) {
        const dropdowns = document.getElementsByClassName('lang-dropdown-menu');
        for (let i = 0; i < dropdowns.length; i++) {
            const openDropdown = dropdowns[i];
            if (openDropdown.classList.contains('show')) {
                openDropdown.classList.remove('show');
            }
        }
    }
    
    const modals = document.querySelectorAll('.modal');
    modals.forEach(modal => {
        if (event.target === modal) {
            modal.classList.remove('show');
        }
    });
}

function formatDate(dateString) {
    const date = new Date(dateString);
    const today = new Date();
    const tomorrow = new Date(today);
    tomorrow.setDate(tomorrow.getDate() + 1);

    if (date.toDateString() === today.toDateString()) {
        return getTranslation('today');
    } else if (date.toDateString() === tomorrow.toDateString()) {
        return getTranslation('tomorrow');
    } else {
        return date.toLocaleDateString(currentLanguage === 'pt' ? 'pt-AO' : currentLanguage, { day: '2-digit', month: '2-digit' });
    }
}

function getSportIcon(sport) {
    const icons = {
        'football': 'fa-futbol',
        'basketball': 'fa-basketball',
        'volleyball': 'fa-volleyball',
        'rugby': 'fa-football',
        'table_tennis': 'fa-table-tennis',
        'tennis': 'fa-baseball'
    };
    return icons[sport] || 'fa-futbol';
}

function createPredictionCard(prediction) {
    const card = document.createElement('div');
    card.className = 'prediction-card';
    card.dataset.sport = prediction.sport || 'football';
    card.dataset.league = (prediction.league || '').toLowerCase().replace(/\s+/g, '-');
    card.dataset.date = prediction.date;

    const confidenceClass = `confidence-${prediction.confidence}`;
    const confidenceText = getTranslation(`${prediction.confidence}Confidence`);
    
    const sportIcon = getSportIcon(prediction.sport);
    const hasDrawOdds = prediction.odds && prediction.odds.draw;

    card.innerHTML = `
        <div class="card-header">
            <span class="league-badge">
                <i class="fas ${sportIcon}"></i> ${prediction.league}
            </span>
            <span class="match-time">${formatDate(prediction.date)} - ${prediction.time}</span>
        </div>
        
        <div class="teams-section">
            <div class="teams">
                <div class="team">
                    <div class="team-name">${prediction.homeTeam}</div>
                </div>
                <div class="vs">VS</div>
                <div class="team">
                    <div class="team-name">${prediction.awayTeam}</div>
                </div>
            </div>
            
            <div class="prediction-badge">
                <div class="prediction-type" data-i18n="aiPrediction">${getTranslation('aiPrediction')}</div>
                <div class="prediction-value">${prediction.prediction}</div>
                <div class="prediction-type">${prediction.predictionCode}</div>
            </div>
            
            <div class="odds-section">
                <div class="odd-item">
                    <div class="odd-label" data-i18n="home">${getTranslation('home')} (1)</div>
                    <div class="odd-value">${prediction.odds.home.toFixed(2)}</div>
                </div>
                ${hasDrawOdds ? `
                <div class="odd-item">
                    <div class="odd-label" data-i18n="draw">${getTranslation('draw')} (X)</div>
                    <div class="odd-value">${prediction.odds.draw.toFixed(2)}</div>
                </div>
                ` : ''}
                <div class="odd-item">
                    <div class="odd-label" data-i18n="away">${getTranslation('away')} (2)</div>
                    <div class="odd-value">${prediction.odds.away.toFixed(2)}</div>
                </div>
            </div>
            
            <div style="text-align: center; margin-top: 1rem;">
                <div class="odd-label" data-i18n="recommendedOdd">${getTranslation('recommendedOdd')}</div>
                <div class="odd-value" style="font-size: 1.5rem;">${prediction.mainOdd.toFixed(2)}</div>
                <div class="probability"><span data-i18n="aiProbability">${getTranslation('aiProbability')}</span>: ${prediction.probability}%</div>
                <span class="confidence-badge ${confidenceClass}">${confidenceText}</span>
            </div>
        </div>
        
        <div class="analysis-section">
            <h3 class="analysis-title">
                <i class="fas fa-robot"></i> <span data-i18n="whyPerfect">${getTranslation('whyPerfect')}</span>
            </h3>
            <ul class="analysis-points">
                ${prediction.analysis.map(point => `<li>${point}</li>`).join('')}
            </ul>
            
            <div class="stats-preview">
                <div class="stat-item">
                    <div class="stat-label" data-i18n="homeForm">${getTranslation('homeForm')}</div>
                    <div class="stat-value">${prediction.stats.homeForm}</div>
                </div>
                <div class="stat-item">
                    <div class="stat-label" data-i18n="awayForm">${getTranslation('awayForm')}</div>
                    <div class="stat-value">${prediction.stats.awayForm}</div>
                </div>
                <div class="stat-item">
                    <div class="stat-label" data-i18n="h2h">${getTranslation('h2h')}</div>
                    <div class="stat-value">${prediction.stats.h2h}</div>
                </div>
                <div class="stat-item">
                    <div class="stat-label" data-i18n="goals">${getTranslation('goals')}</div>
                    <div class="stat-value">${prediction.stats.goals}</div>
                </div>
            </div>
        </div>
        
        <div class="card-footer">
            <button class="bet-button" onclick="window.open('https://bantubet.co.ao/affiliates/?btag=CR7_l358996', '_blank')">
                <img src="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 200 60'%3E%3Crect fill='%23FFFFFF' width='200' height='60' rx='5'/%3E%3Ctext x='100' y='35' font-family='Arial, sans-serif' font-size='20' font-weight='bold' fill='%23FF6B00' text-anchor='middle'%3EBANTUBET%3C/text%3E%3C/svg%3E" alt="Bantubet">
                <span data-i18n="betNow">${getTranslation('betNow')}</span>
            </button>
        </div>
    `;

    return card;
}

function filterPredictions() {
    const today = new Date();
    today.setHours(0, 0, 0, 0);
    
    return predictions.filter(pred => {
        const predDate = new Date(pred.date);
        predDate.setHours(0, 0, 0, 0);
        
        const dayDiff = Math.floor((predDate - today) / (1000 * 60 * 60 * 24));
        
        let dateMatch = false;
        switch(currentFilter) {
            case 'hoje':
                dateMatch = dayDiff === 0;
                break;
            case 'amanha':
                dateMatch = dayDiff === 1;
                break;
            case 'proximo':
                dateMatch = dayDiff >= 0 && dayDiff <= 3;
                break;
            case 'passado':
                dateMatch = dayDiff < 0;
                break;
            default:
                dateMatch = true;
        }
        
        return dateMatch;
    });
}

function showLoading(container) {
    container.innerHTML = `
        <div class="loading">
            <i class="fas fa-spinner fa-spin"></i>
            <p data-i18n="loading">${getTranslation('loading')}</p>
        </div>
    `;
}

function renderPredictions() {
    const highlightsContainer = document.getElementById('highlights-container');
    const leaguesContainer = document.getElementById('leagues-container');
    const allContainer = document.getElementById('all-predictions-container');
    
    if (isLoading) {
        showLoading(highlightsContainer);
        leaguesContainer.innerHTML = '';
        allContainer.innerHTML = '';
        return;
    }
    
    const filtered = filterPredictions();
    const highlights = filtered.filter(p => p.highlight);
    const otherPredictions = filtered.filter(p => !p.highlight);
    
    highlightsContainer.innerHTML = '';
    leaguesContainer.innerHTML = '';
    allContainer.innerHTML = '';
    
    if (highlights.length === 0 && filtered.length === 0) {
        highlightsContainer.innerHTML = `
            <div class="no-predictions">
                <i class="fas fa-calendar-times"></i>
                <h3 data-i18n="noMatches">${getTranslation('noMatches')}</h3>
                <p data-i18n="noMatchesDesc">${getTranslation('noMatchesDesc')}</p>
            </div>
        `;
        return;
    }
    
    highlights.forEach(pred => {
        highlightsContainer.appendChild(createPredictionCard(pred));
    });
    
    otherPredictions.forEach(pred => {
        allContainer.appendChild(createPredictionCard(pred));
    });
}

async function loadPredictions(sport = 'football') {
    try {
        console.log(`Carregando prognósticos REAIS para ${sport}...`);
        isLoading = true;
        renderPredictions();
        
        const url = sport === 'all' ? '/api/predictions' : `/api/predictions?sport=${sport}`;
        const response = await fetch(url);
        
        if (!response.ok) {
            throw new Error('Erro ao carregar prognósticos');
        }
        
        const data = await response.json();
        console.log(`✅ ${data.length} prognósticos REAIS recebidos`);
        predictions = data;
        isLoading = false;
        renderPredictions();
    } catch (error) {
        console.error('❌ Erro:', error);
        isLoading = false;
        const highlightsContainer = document.getElementById('highlights-container');
        if (highlightsContainer) {
            highlightsContainer.innerHTML = `
                <div class="no-predictions">
                    <i class="fas fa-exclamation-triangle"></i>
                    <h3>Erro ao carregar prognósticos</h3>
                    <p>Verifique se a chave API_FOOTBALL_KEY está configurada corretamente.</p>
                    <p style="font-size: 0.9rem; color: #888;">${error.message}</p>
                </div>
            `;
        }
    }
}

document.addEventListener('DOMContentLoaded', function() {
    document.querySelectorAll('.sport-btn').forEach(btn => {
        btn.classList.remove('active');
    });
    const footballBtn = document.querySelector('[data-sport="football"]');
    if (footballBtn) {
        footballBtn.classList.add('active');
    }
    
    loadPredictions('football');
    
    document.querySelectorAll('.filter-tab').forEach(tab => {
        tab.addEventListener('click', function() {
            document.querySelectorAll('.filter-tab').forEach(t => t.classList.remove('active'));
            this.classList.add('active');
            currentFilter = this.dataset.filter;
            renderPredictions();
        });
    });
    
    document.getElementById('custom-date')?.addEventListener('change', function(e) {
        const selectedDate = new Date(e.target.value);
        const today = new Date();
        today.setHours(0, 0, 0, 0);
        
        if (selectedDate < today) {
            currentFilter = 'passado';
        } else if (selectedDate.toDateString() === today.toDateString()) {
            currentFilter = 'hoje';
        } else {
            currentFilter = 'proximo';
        }
        
        document.querySelectorAll('.filter-tab').forEach(t => t.classList.remove('active'));
        renderPredictions();
    });
});
