"""
Web scraping utilities for extracting reviews from e-commerce platforms
"""
import requests
from bs4 import BeautifulSoup
import time
import re
from urllib.parse import urlparse
import warnings

warnings.filterwarnings('ignore')

class ReviewScraper:
    """
    Scrape reviews from various e-commerce platforms
    """
    
    HEADERS = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.5',
        'Accept-Encoding': 'gzip, deflate',
        'Connection': 'keep-alive',
        'Upgrade-Insecure-Requests': '1'
    }
    
    def __init__(self):
        """Initialize scraper"""
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)
    
    @staticmethod
    def validate_url(url):
        """
        Validate if URL is valid
        
        Args:
            url (str): URL to validate
            
        Returns:
            bool: True if valid URL
        """
        try:
            result = urlparse(url)
            return all([result.scheme, result.netloc])
        except:
            return False
    
    @staticmethod
    def get_platform(url):
        """
        Detect e-commerce platform from URL
        
        Args:
            url (str): Product URL
            
        Returns:
            str: Platform name
        """
        url_lower = url.lower()
        
        if 'amazon' in url_lower:
            return 'amazon'
        elif 'flipkart' in url_lower:
            return 'flipkart'
        elif 'ebay' in url_lower:
            return 'ebay'
        elif 'aliexpress' in url_lower:
            return 'aliexpress'
        elif 'etsy' in url_lower:
            return 'etsy'
        else:
            return 'generic'
    
    @staticmethod
    def is_valid_review(text):
        """
        Validate if extracted text is a real review
        
        Args:
            text (str): Text to validate
            
        Returns:
            bool: True if text appears to be a real review
        """
        if not text:
            return False
        
        # Remove extra whitespace
        text = ' '.join(text.split())
        
        # Check minimum length (at least 3 words for very short reviews with strong opinions)
        word_count = len(text.split())
        if word_count < 3:
            print(f"[SCRAPER VALIDATION] Rejected: Too short ({word_count} words)")
            return False
        
        # Ignore system-generated/non-review text patterns
        non_review_patterns = [
            r'^(order|shipped|arrived|delivered|delivered to)',
            r'^(package|item|product) (arrived|delivered|shipped)',
            r'^(tracking|delivery|shipment)',
            r'^(amazon|seller|returns?|refund|replacement)',
            r'^(not?|yes|no|ok)$',  # Single word responses
            r'^(thanks?|thank you|appreciate)',
            r'^(note for seller|message|comment)',
            r'^(location|region|city|address)',
            r'(order.*placed|order.*confirmed|cancelled)',
            r'(expected.*delivery|will arrive)',
            r'(this is a gift|gift wrap)',
            r'(waiting for|pending|in transit)',
        ]
        
        text_lower = text.lower()
        for pattern in non_review_patterns:
            if re.search(pattern, text_lower):
                print(f"[SCRAPER VALIDATION] Rejected: Matches non-review pattern")
                return False
        
        # Check if text contains typical review language
        opinion_words = [
            'good', 'bad', 'great', 'terrible', 'excellent', 'poor', 'amazing',
            'quality', 'price', 'value', 'recommend', 'satisfied', 'happy',
            'disappointed', 'like', 'love', 'hate', 'waste', 'money', 'worth',
            'product', 'item', 'delivery', 'service', 'experience', 'purchase',
            'disappointed', 'awesome', 'horrible', 'perfect', 'scam', 'investment'
        ]
        
        has_opinion = any(word in text_lower for word in opinion_words)
        
        # Must either have opinion words or be reasonably long
        if not has_opinion and word_count < 10:
            print(f"[SCRAPER VALIDATION] Rejected: No opinion words ({word_count} words)")
            return False
        
        # Check for excessive repetition (fake indicator but also spam)
        # Only reject if VERY repetitive
        words = text.split()
        unique_ratio = len(set(words)) / len(words) if words else 0
        if unique_ratio < 0.4:  # Less than 40% unique words
            print(f"[SCRAPER VALIDATION] Rejected: Excessive repetition (unique ratio: {unique_ratio:.2f})")
            return False
        
        return True
    
    def scrape_amazon(self, url):
        """
        Scrape reviews from Amazon product page using proper selectors
        
        Args:
            url (str): Amazon product URL
            
        Returns:
            list: List of review dictionaries
        """
        reviews = []
        print(f"[SCRAPER] Attempting to scrape Amazon: {url[:60]}...")
        
        try:
            response = self.session.get(url, timeout=10)
            response.raise_for_status()
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # PRIMARY SELECTOR: Amazon's main review body container
            # Using data-hook="review-body" attribute
            print(f"[SCRAPER] Searching for review containers with data-hook='review-body'...")
            review_bodies = soup.find_all('span', {'data-hook': 'review-body'})
            print(f"[SCRAPER] Found {len(review_bodies)} review body containers")
            
            if not review_bodies:
                # Fallback selectors
                print(f"[SCRAPER] Fallback: Searching with alternative selectors...")
                alt_selectors = [
                    soup.find_all('div', {'class': re.compile(r'a-row.*review-content')}),
                    soup.find_all('div', {'id': re.compile(r'customer-reviews')}),
                    soup.find_all('span', {'class': 'a-size-base review-text'}),
                ]
                
                for alt_result in alt_selectors:
                    if alt_result:
                        print(f"[SCRAPER] Found {len(alt_result)} containers with fallback selector")
                        review_bodies = alt_result
                        break
            
            print(f"[SCRAPER] Processing {len(review_bodies)} review containers...")
            
            seen_reviews = set()  # Track duplicates
            for idx, review_elem in enumerate(review_bodies[:25], 1):  # Limit to first 25
                try:
                    # Extract review text
                    review_text = review_elem.get_text(strip=True)
                    
                    if not review_text or len(review_text) < 10:
                        continue
                    
                    # Check for duplicates
                    if review_text in seen_reviews:
                        print(f"[SCRAPER] Review #{idx}: Duplicate, skipping")
                        continue
                    
                    # Validate review text
                    if not self.is_valid_review(review_text):
                        print(f"[SCRAPER] Review #{idx}: Validation failed")
                        continue
                    
                    seen_reviews.add(review_text)
                    
                    # Try to find parent container for rating and reviewer info
                    parent = review_elem.find_parent('div', {'class': re.compile(r'review.*')})
                    if not parent:
                        parent = review_elem.find_parent('div')
                    
                    # Extract rating
                    rating = None
                    if parent:
                        rating_elem = parent.find('i', {'class': re.compile(r'a-icon-star')})
                        if rating_elem:
                            try:
                                rating_text = rating_elem.get_text(strip=True)
                                rating = float(rating_text.split()[0])
                            except:
                                pass
                    
                    # Extract reviewer name
                    reviewer_name = 'Anonymous'
                    if parent:
                        reviewer = parent.find('span', {'class': re.compile(r'a-profile-name')})
                        if reviewer:
                            reviewer_name = reviewer.get_text(strip=True)
                    
                    review_obj = {
                        'text': review_text[:500],  # Limit text length
                        'rating': rating if rating else 3.0,
                        'reviewer': reviewer_name,
                        'platform': 'Amazon'
                    }
                    
                    reviews.append(review_obj)
                    print(f"[SCRAPER] Review #{idx} (✓ Valid): {review_text[:70]}...")
                    
                except Exception as e:
                    print(f"[SCRAPER] Review #{idx}: Parse error - {str(e)[:50]}")
                    continue
            
            print(f"\n[SCRAPER] ✓ Successfully extracted {len(reviews)} valid reviews from Amazon")
        
        except Exception as e:
            print(f"[SCRAPER] ✗ Error scraping Amazon: {e}")
            return []
        
        return reviews
    
    def scrape_flipkart(self, url):
        """
        Scrape reviews from Flipkart product page using proper selectors
        
        Args:
            url (str): Flipkart product URL
            
        Returns:
            list: List of review dictionaries
        """
        reviews = []
        print(f"[SCRAPER] Attempting to scrape Flipkart: {url[:60]}...")
        
        try:
            response = self.session.get(url, timeout=10)
            response.raise_for_status()
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # PRIMARY SELECTOR: Flipkart's review text container
            # Using class "t-ZTKy" for review content
            print(f"[SCRAPER] Searching for review containers with class 't-ZTKy'...")
            review_containers = soup.find_all('div', {'class': 't-ZTKy'})
            print(f"[SCRAPER] Found {len(review_containers)} review containers with class 't-ZTKy'")
            
            if not review_containers:
                # Fallback: Try alternative Flipkart selectors
                print(f"[SCRAPER] Fallback: Searching with alternative Flipkart selectors...")
                alt_selectors = [
                    soup.find_all('div', {'class': re.compile(r'review-content|reviewContent')}),
                    soup.find_all('div', {'class': re.compile(r'_1PZc_')}),  # Another Flipkart review class
                    soup.find_all('p', {'class': re.compile(r'review')}),
                ]
                
                for alt_result in alt_selectors:
                    if alt_result:
                        print(f"[SCRAPER] Found {len(alt_result)} containers with fallback selector")
                        review_containers = alt_result
                        break
            
            print(f"[SCRAPER] Processing {len(review_containers)} review containers...")
            
            seen_reviews = set()
            for idx, review_elem in enumerate(review_containers[:25], 1):  # Limit to first 25
                try:
                    # Extract review text
                    review_text = review_elem.get_text(strip=True)
                    
                    if not review_text or len(review_text) < 10:
                        continue
                    
                    # Check for duplicates
                    if review_text in seen_reviews:
                        print(f"[SCRAPER] Review #{idx}: Duplicate, skipping")
                        continue
                    
                    # Validate review text
                    if not self.is_valid_review(review_text):
                        print(f"[SCRAPER] Review #{idx}: Validation failed")
                        continue
                    
                    seen_reviews.add(review_text)
                    
                    # Find parent container for rating and reviewer info
                    parent = review_elem.find_parent('div', {'class': re.compile(r'review')})
                    if not parent:
                        parent = review_elem.find_parent('div')
                    
                    # Extract rating
                    rating = None
                    if parent:
                        # Flipkart rating - look for star icons or rating text
                        rating_elem = parent.find(class_=re.compile(r'star|rating|_1t2oC', re.I))
                        if rating_elem:
                            try:
                                rating_text = rating_elem.get_text(strip=True)
                                # Extract first number
                                match = re.search(r'(\d+\.?\d*)', rating_text)
                                if match:
                                    rating = float(match.group(1))
                            except:
                                pass
                    
                    # Extract reviewer name
                    reviewer_name = 'Anonymous'
                    if parent:
                        reviewer = parent.find(class_=re.compile(r'reviewer|user|author', re.I))
                        if reviewer:
                            reviewer_name = reviewer.get_text(strip=True)
                    
                    review_obj = {
                        'text': review_text[:500],  # Limit text length
                        'rating': rating if rating else 3.0,
                        'reviewer': reviewer_name,
                        'platform': 'Flipkart'
                    }
                    
                    reviews.append(review_obj)
                    print(f"[SCRAPER] Review #{idx} (✓ Valid): {review_text[:70]}...")
                    
                except Exception as e:
                    print(f"[SCRAPER] Review #{idx}: Parse error - {str(e)[:50]}")
                    continue
            
            print(f"\n[SCRAPER] ✓ Successfully extracted {len(reviews)} valid reviews from Flipkart")
        
        except Exception as e:
            print(f"[SCRAPER] ✗ Error scraping Flipkart: {e}")
            return []
        
        return reviews
    
    def scrape_generic(self, url):
        """
        Generic review scraping for any website with improved validation
        
        Args:
            url (str): Website URL
            
        Returns:
            list: List of review dictionaries
        """
        reviews = []
        print(f"[SCRAPER] Attempting generic scrape: {url[:60]}...")
        
        try:
            response = self.session.get(url, timeout=10)
            response.raise_for_status()
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Collection of strategies to find review containers, in priority order
            print(f"[SCRAPER] Trying multiple strategies to locate reviews...")
            strategy_results = []
            
            # Strategy 1: Look for elements with 'review' in class/id
            print(f"[SCRAPER] Strategy 1: Looking for 'review' in class/id...")
            review_elements = soup.find_all(class_=re.compile('review', re.I))
            if review_elements:
                strategy_results.append(('review class pattern', review_elements[:20]))
                print(f"[SCRAPER] Strategy 1 found {len(review_elements)} elements")
            
            # Strategy 2: Look for 'comment' or 'feedback'
            if not strategy_results:
                print(f"[SCRAPER] Strategy 2: Looking for 'comment' or 'feedback'...")
                comment_elements = soup.find_all(class_=re.compile('comment|feedback', re.I))
                if comment_elements:
                    strategy_results.append(('comment/feedback class pattern', comment_elements[:20]))
                    print(f"[SCRAPER] Strategy 2 found {len(comment_elements)} elements")
            
            # Strategy 3: Look for 'rating' or 'star'
            if not strategy_results:
                print(f"[SCRAPER] Strategy 3: Looking for 'rating' or 'star'...")
                rating_elements = soup.find_all(class_=re.compile('rating|star', re.I))
                if rating_elements:
                    strategy_results.append(('rating/star class pattern', rating_elements[:20]))
                    print(f"[SCRAPER] Strategy 3 found {len(rating_elements)} elements")
            
            # Strategy 4: Look for article tags (common for reviews)
            if not strategy_results:
                print(f"[SCRAPER] Strategy 4: Looking for article tags...")
                articles = soup.find_all('article')
                if articles:
                    strategy_results.append(('article tags', articles[:20]))
                    print(f"[SCRAPER] Strategy 4 found {len(articles)} elements")
            
            # Strategy 5: Look for divs with substantial text content
            if not strategy_results:
                print(f"[SCRAPER] Strategy 5: Looking for divs with substantial text...")
                large_divs = [
                    d for d in soup.find_all('div') 
                    if 100 < len(d.get_text(strip=True)) < 2000
                ][:20]
                if large_divs:
                    strategy_results.append(('large text divs', large_divs))
                    print(f"[SCRAPER] Strategy 5 found {len(large_divs)} elements")
            
            if not strategy_results:
                print(f"[SCRAPER] ✗ No review containers found using any strategy")
                return []
            
            strategy_name, review_containers = strategy_results[0]
            print(f"[SCRAPER] Using strategy: {strategy_name} with {len(review_containers)} containers\n")
            
            # Extract reviews with validation
            seen_reviews = set()
            for idx, container in enumerate(review_containers, 1):
                try:
                    # Try to extract meaningful text from container
                    review_text = None
                    
                    # Priority 1: Look for paragraph tags
                    p_elem = container.find('p')
                    if p_elem:
                        review_text = p_elem.get_text(strip=True)
                    
                    # Priority 2: Look for span tags
                    if not review_text:
                        span_elem = container.find('span', class_=re.compile('text|content|body', re.I))
                        if span_elem:
                            review_text = span_elem.get_text(strip=True)
                    
                    # Priority 3: Look for div with specific classes
                    if not review_text:
                        div_elem = container.find('div', class_=re.compile('text|content|body|review', re.I))
                        if div_elem:
                            review_text = div_elem.get_text(strip=True)
                    
                    # Priority 4: Use container's direct text (as last resort)
                    if not review_text:
                        review_text = container.get_text(strip=True)
                    
                    # Clean and validate text
                    if not review_text:
                        print(f"[SCRAPER] Review #{idx}: No text found")
                        continue
                    
                    # Remove extra whitespace
                    review_text = ' '.join(review_text.split())
                    
                    # Check length constraints (valid review should be 20-2000 chars)
                    if len(review_text) < 20 or len(review_text) > 2000:
                        print(f"[SCRAPER] Review #{idx}: Invalid length ({len(review_text)} chars)")
                        continue
                    
                    # Check for duplicates
                    if review_text in seen_reviews:
                        print(f"[SCRAPER] Review #{idx}: Duplicate, skipping")
                        continue
                    
                    # Validate review content
                    if not self.is_valid_review(review_text):
                        print(f"[SCRAPER] Review #{idx}: Content validation failed")
                        continue
                    
                    seen_reviews.add(review_text)
                    
                    # Try to extract rating if available
                    rating = None
                    rating_elem = container.find(class_=re.compile('rating|star|score', re.I))
                    if rating_elem:
                        try:
                            rating_text = rating_elem.get_text(strip=True)
                            match = re.search(r'(\d+\.?\d*)', rating_text)
                            if match:
                                rating = float(match.group(1))
                                if rating > 10:  # Likely percentage, convert to 5-star
                                    rating = rating / 20
                        except:
                            pass
                    
                    review_obj = {
                        'text': review_text[:500],  # Limit to 500 chars
                        'rating': rating if rating else 3.0,
                        'reviewer': 'Anonymous',
                        'platform': 'Generic'
                    }
                    
                    reviews.append(review_obj)
                    print(f"[SCRAPER] Review #{idx} (✓ Valid): {review_text[:70]}...")
                    
                    # Stop after finding enough reviews
                    if len(reviews) >= 10:
                        break
                    
                except Exception as e:
                    print(f"[SCRAPER] Review #{idx}: Processing error - {str(e)[:50]}")
                    continue
            
            print(f"\n[SCRAPER] ✓ Successfully extracted {len(reviews)} valid reviews from generic site")
        
        except Exception as e:
            print(f"[SCRAPER] ✗ Error scraping website: {e}")
            return []
        
        return reviews
    
    def scrape_reviews(self, url):
        """
        Scrape reviews from given URL
        
        Args:
            url (str): Product/website URL
            
        Returns:
            tuple: (reviews_list, platform)
        """
        print(f"\n[SCRAPER] Starting review scraping...")
        print(f"[SCRAPER] URL: {url}")
        
        if not self.validate_url(url):
            print(f"[SCRAPER] Invalid URL format")
            return [], 'invalid'
        
        platform = self.get_platform(url)
        print(f"[SCRAPER] Detected platform: {platform}")
        
        try:
            if platform == 'amazon':
                reviews = self.scrape_amazon(url)
            elif platform == 'flipkart':
                reviews = self.scrape_flipkart(url)
            else:
                reviews = self.scrape_generic(url)
            
            if reviews:
                print(f"[SCRAPER] Successfully scraped {len(reviews)} reviews")
                if len(reviews) > 0:
                    print(f"[SCRAPER] Sample review: {reviews[0]['text'][:80]}...")
            else:
                print(f"[SCRAPER] No reviews found - will use fallback sample data")
            
            time.sleep(1)  # Be respectful to servers
            return reviews, platform
        
        except Exception as e:
            print(f"[SCRAPER] Exception during scraping: {e}")
            print(f"[SCRAPER] Will use fallback sample data")
            return [], platform
    
    def create_sample_reviews(self):
        """
        Create sample reviews for testing/demo purposes
        
        Returns:
            list: List of sample review dictionaries
        """
        sample_reviews = [
            {
                'text': 'Amazing product! Very satisfied with quality and delivery.',
                'rating': 5.0,
                'reviewer': 'John Doe',
                'platform': 'Sample'
            },
            {
                'text': 'Best purchase ever made! Highly recommended for everyone.',
                'rating': 5.0,
                'reviewer': 'Jane Smith',
                'platform': 'Sample'
            },
            {
                'text': 'Product arrived on time and works perfectly. Great value!',
                'rating': 4.0,
                'reviewer': 'Mike Johnson',
                'platform': 'Sample'
            },
            {
                'text': 'Not as described. Terrible quality. Waste of money.',
                'rating': 1.0,
                'reviewer': 'Sarah Williams',
                'platform': 'Sample'
            },
            {
                'text': 'Good product but took long to deliver. Average customer service.',
                'rating': 3.0,
                'reviewer': 'David Brown',
                'platform': 'Sample'
            },
            {
                'text': 'Excellent! Exceeded expectations. Will buy again soon.',
                'rating': 5.0,
                'reviewer': 'Emma Davis',
                'platform': 'Sample'
            },
            {
                'text': 'Worst product ever! Complete scam. Avoid at all costs.',
                'rating': 1.0,
                'reviewer': 'Robert Miller',
                'platform': 'Sample'
            },
            {
                'text': 'Decent product for the price. Works as expected.',
                'rating': 3.5,
                'reviewer': 'Lisa Anderson',
                'platform': 'Sample'
            },
        ]
        
        return sample_reviews
