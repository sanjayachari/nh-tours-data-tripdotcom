#!/usr/bin/env python3
"""
Extract popular Indian cities from Trip.com things-to-do section
"""

import asyncio
from playwright.async_api import async_playwright

async def extract_cities():
    """Extract popular cities from Trip.com India things-to-do page"""
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={'width': 375, 'height': 812},
            user_agent='Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.5 Mobile/15E148 Safari/604.1'
        )
        
        page = await context.new_page()
        
        # Go to Trip.com India things-to-do page
        url = "https://us.trip.com/m/things-to-do/country/100.html"
        print(f"Loading: {url}")
        await page.goto(url, wait_until="domcontentloaded", timeout=60000)
        await page.wait_for_timeout(5000)
        
        # Scroll to load all content
        for _ in range(5):
            await page.evaluate('window.scrollTo(0, document.body.scrollHeight)')
            await page.wait_for_timeout(1000)
        
        # Extract city links - try multiple patterns
        cities = await page.evaluate('''() => {
            const result = [];
            const seen = new Set();
            
            // Try different selectors for city links
            const selectors = [
                'a[href*="/things-to-do/city/"]',
                'a[href*="/things-to-do/list?city="]',
                'a[href*="sitedistid="]',
                '[class*="city"] a',
                '[class*="destination"] a'
            ];
            
            for (const selector of selectors) {
                const links = document.querySelectorAll(selector);
                links.forEach(link => {
                    const href = link.href;
                    const text = link.textContent.trim();
                    if (text && href && text.length > 1 && text.length < 50) {
                        // Extract city ID from URL patterns
                        let id = null;
                        const cityMatch = href.match(/\\/things-to-do\\/city\\/(\\d+)/);
                        const distMatch = href.match(/sitedistid=(\\d+)/);
                        
                        if (cityMatch) id = cityMatch[1];
                        else if (distMatch) id = distMatch[1];
                        
                        if (id && !seen.has(text)) {
                            seen.add(text);
                            result.push({
                                name: text,
                                id: id,
                                url: href
                            });
                        }
                    }
                });
            }
            
            return result;
        }''')
        
        await browser.close()
        
        return cities

if __name__ == "__main__":
    cities = asyncio.run(extract_cities())
    
    print(f"\nFound {len(cities)} cities:")
    for city in cities:
        print(f"  {city['name']} (ID: {city['id']}) - {city['url']}")
    
    # Save to file
    with open('cities.json', 'w') as f:
        import json
        json.dump(cities, f, indent=2)
    
    print(f"\nSaved to cities.json")
