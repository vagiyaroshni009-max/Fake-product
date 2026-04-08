/**
 * Dashboard Module
 * Handles review analysis, display, and user interactions
 */

// Global state
let currentAnalysisResults = [];
let currentProductId = null;

document.addEventListener('DOMContentLoaded', function() {
    setupEventListeners();
    loadAnalysisHistory();
});

/**
 * Setup all event listeners for dashboard
 */
function setupEventListeners() {
    const analyzeForm = document.getElementById('analyzeForm');
    const sampleBtn = document.getElementById('sampleBtn');

    if (analyzeForm) {
        analyzeForm.addEventListener('submit', handleAnalyzeSubmit);
    }

    if (sampleBtn) {
        sampleBtn.addEventListener('click', function(e) {
            e.preventDefault();
            analyzeReviews(null, true);
        });
    }

    setupHistoryNavigation();
}

/**
 * Handle form submission for URL analysis
 * @param {Event} e 
 */
async function handleAnalyzeSubmit(e) {
    e.preventDefault();

    const urlInput = document.getElementById('productUrl');
    const url = urlInput.value.trim();

    // Validate URL
    if (!url) {
        showUrlError('Please enter a product URL');
        return;
    }

    if (!isValidUrl(url)) {
        showUrlError('Please enter a valid URL');
        return;
    }

    clearUrlError();
    analyzeReviews(url, false);
}

/**
 * Analyze reviews from URL or use sample data
 * @param {string|null} url - Product URL or null for sample
 * @param {boolean} useSample - Use sample data
 */
async function analyzeReviews(url, useSample) {
    const loadingSection = document.getElementById('loadingSection');
    const resultsSection = document.getElementById('resultsSection');
    const historySection = document.getElementById('historySection');

    // Hide previous results
    resultsSection.style.display = 'none';
    historySection.style.display = 'none';

    // Show loading
    loadingSection.style.display = 'block';

    try {
        const response = await fetch('/api/analyze', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                url: url,
                use_sample: useSample
            })
        });

        const data = await response.json();

        if (response.ok) {
            currentAnalysisResults = data.reviews;
            currentProductId = data.product_id;
            displayResults(data);
            document.getElementById('productUrl').value = '';
        } else {
            showAnalysisError(data.message);
        }
    } catch (error) {
        showAnalysisError('An error occurred during analysis. Please try again.');
        console.error('Analysis error:', error);
    } finally {
        loadingSection.style.display = 'none';
    }
}

/**
 * Display analysis results
 * @param {Object} data - Analysis results from API
 */
function displayResults(data) {
    const resultsSection = document.getElementById('resultsSection');
    const reviewsList = document.getElementById('reviewsList');

    // Update statistics
    const totalReviews = data.reviews.length;
    const fakeCount = data.reviews.filter(r => r.prediction === 'Fake').length;
    const genuineCount = totalReviews - fakeCount;
    const fakePercentage = totalReviews > 0 ? ((fakeCount / totalReviews) * 100).toFixed(1) : 0;

    document.getElementById('totalReviews').textContent = totalReviews;
    document.getElementById('fakeCount').textContent = fakeCount;
    document.getElementById('genuineCount').textContent = genuineCount;
    document.getElementById('fakePercentage').textContent = fakePercentage + '%';

    // Clear previous reviews
    reviewsList.innerHTML = '';

    // Display each review
    data.reviews.forEach((review, index) => {
        const reviewCard = createReviewCard(review, index);
        reviewsList.appendChild(reviewCard);
    });

    resultsSection.style.display = 'block';
    resultsSection.scrollIntoView({ behavior: 'smooth' });
}

/**
 * Create a review card element
 * @param {Object} review 
 * @param {number} index 
 * @returns {HTMLElement}
 */
function createReviewCard(review, index) {
    const card = document.createElement('div');
    card.className = `review-card ${review.prediction === 'Genuine' ? 'genuine' : 'fake'}`;

    const sentimentIcon = getSentimentIcon(review.sentiment);
    const duplicateIndicator = review.is_duplicate ? '<span> • Duplicate</span>' : '';
    const anomalyIndicator = review.is_anomaly ? '<span> • Anomaly</span>' : '';

    card.innerHTML = `
        <div class="review-header">
            <div class="review-title">Review #${index + 1}</div>
            <span class="review-badge ${review.prediction === 'Genuine' ? 'badge-genuine' : 'badge-fake'}">
                ${review.prediction}
            </span>
        </div>

        <div class="review-text">
            "${review.text}"
        </div>

        <div class="review-meta">
            <div class="meta-item">
                <span class="meta-label">By:</span>
                <span>${escapeHtml(review.reviewer)}</span>
            </div>
            ${review.rating ? `
                <div class="meta-item">
                    <span class="meta-label">Rating:</span>
                    <span>${review.rating}/5.0 ⭐</span>
                </div>
            ` : ''}
        </div>

        <div class="review-stats">
            <div class="stat-item">
                <div class="stat-item-label">Confidence</div>
                <div class="stat-item-value">${review.confidence}%</div>
            </div>
            <div class="stat-item">
                <div class="stat-item-label">Sentiment</div>
                <div class="stat-item-value">${sentimentIcon} ${review.sentiment}</div>
            </div>
            ${review.is_duplicate ? `
                <div class="stat-item">
                    <div class="stat-item-label">⚠️ Duplicate</div>
                </div>
            ` : ''}
            ${review.is_anomaly ? `
                <div class="stat-item">
                    <div class="stat-item-label">⚠️ Anomaly</div>
                </div>
            ` : ''}
        </div>
    `;

    return card;
}

/**
 * Get sentiment icon
 * @param {string} sentiment 
 * @returns {string}
 */
function getSentimentIcon(sentiment) {
    const icons = {
        'Positive': '😊',
        'Negative': '😞',
        'Neutral': '😐'
    };
    return icons[sentiment] || sentiment;
}

/**
 * Load analysis history
 */
async function loadAnalysisHistory() {
    try {
        const response = await fetch('/api/history');
        const data = await response.json();

        if (data.success && data.history.length > 0) {
            displayHistory(data.history);
        }
    } catch (error) {
        console.error('Error loading history:', error);
    }
}

/**
 * Display analysis history
 * @param {Array} history 
 */
function displayHistory(history) {
    const historyList = document.getElementById('historyList');

    if (historyList) {
        historyList.innerHTML = '';

        history.forEach(item => {
            const historyItem = document.createElement('div');
            historyItem.className = 'history-item';

            const date = new Date(item.analysis_date).toLocaleDateString();
            const fakePercent = item.fake_percentage ? item.fake_percentage.toFixed(1) : 0;

            historyItem.innerHTML = `
                <div class="history-info">
                    <h3>${truncateText(item.url || 'Sample Product', 50)}</h3>
                    <p>Analyzed on: ${date}</p>
                </div>
                <div class="history-stats">
                    <p><strong>${item.total_reviews}</strong> reviews</p>
                    <p><strong>${fakePercent}%</strong> fake</p>
                    <button class="btn btn-primary" onclick="viewProductDetails(${item.product_id})">
                        View Details
                    </button>
                </div>
            `;

            historyList.appendChild(historyItem);
        });

        const historySection = document.getElementById('historySection');
        if (historySection) {
            historySection.style.display = 'block';
        }
    }
}

/**
 * Setup history navigation
 */
function setupHistoryNavigation() {
    const historyLink = document.querySelector('.nav-link[href="#history"]');

    if (historyLink) {
        historyLink.addEventListener('click', function(e) {
            e.preventDefault();
            const historySection = document.getElementById('historySection');
            const resultsSection = document.getElementById('resultsSection');

            resultsSection.style.display = 'none';
            historySection.style.display = 'block';
            historySection.scrollIntoView({ behavior: 'smooth' });
            loadAnalysisHistory();
        });
    }
}

/**
 * View product details
 * @param {number} productId 
 */
async function viewProductDetails(productId) {
    try {
        const response = await fetch(`/api/product/${productId}`);
        const data = await response.json();

        if (data.success) {
            displayProductModal(data.product, data.reviews, data.summary);
        } else {
            showAnalysisError(data.message);
        }
    } catch (error) {
        showAnalysisError('Error loading product details');
        console.error('Error:', error);
    }
}

/**
 * Display product details in modal
 * @param {Object} product 
 * @param {Array} reviews 
 * @param {Object} summary 
 */
function displayProductModal(product, reviews, summary) {
    const modal = document.getElementById('reviewModal');
    const modalBody = document.getElementById('modalBody');

    const fakePercent = summary ? summary.fake_percentage.toFixed(1) : 0;

    modalBody.innerHTML = `
        <h2>Product Analysis Details</h2>
        <p><strong>URL:</strong> ${product.url}</p>
        <p><strong>Analyzed:</strong> ${new Date(product.created_at).toLocaleString()}</p>

        <h3>Summary</h3>
        <p>Total Reviews: ${reviews.length}</p>
        <p>Fake Reviews: ${summary ? summary.fake_count : 0} (${fakePercent}%)</p>
        <p>Genuine Reviews: ${summary ? summary.genuine_count : 0}</p>

        <h3>Reviews</h3>
        <div id="modalReviews"></div>
    `;

    const modalReviews = document.getElementById('modalReviews');
    reviews.forEach((review, index) => {
        const card = createReviewCard(review, index);
        modalReviews.appendChild(card);
    });

    modal.style.display = 'block';

    // Close button
    document.querySelector('.close').onclick = function() {
        modal.style.display = 'none';
    }

    window.onclick = function(event) {
        if (event.target === modal) {
            modal.style.display = 'none';
        }
    }
}

/**
 * Validate URL format
 * @param {string} url 
 * @returns {boolean}
 */
function isValidUrl(url) {
    try {
        new URL(url);
        return true;
    } catch (error) {
        return false;
    }
}

/**
 * Show URL validation error
 * @param {string} message 
 */
function showUrlError(message) {
    const errorElement = document.getElementById('urlError');
    if (errorElement) {
        errorElement.textContent = message;
    }
}

/**
 * Clear URL validation error
 */
function clearUrlError() {
    const errorElement = document.getElementById('urlError');
    if (errorElement) {
        errorElement.textContent = '';
    }
}

/**
 * Show analysis error message
 * @param {string} message 
 */
function showAnalysisError(message) {
    const resultsSection = document.getElementById('resultsSection');
    resultsSection.style.display = 'none';

    alert(message);
}

/**
 * Escape HTML entities to prevent XSS
 * @param {string} text 
 * @returns {string}
 */
function escapeHtml(text) {
    const map = {
        '&': '&amp;',
        '<': '&lt;',
        '>': '&gt;',
        '"': '&quot;',
        "'": '&#039;'
    };
    return text.replace(/[&<>"']/g, m => map[m]);
}

/**
 * Truncate text to specified length
 * @param {string} text 
 * @param {number} length 
 * @returns {string}
 */
function truncateText(text, length) {
    if (text.length > length) {
        return text.substring(0, length) + '...';
    }
    return text;
}
