#!/usr/bin/env python3
"""
Extract ALL product IDs from Trip.com tour list page with pagination
"""

import asyncio
from playwright.async_api import async_playwright
import re
import json

async def extract_all_product_ids(url, cookies_file=None, save_cookies=None, headless=True):
    """
    Extract all product IDs from a Trip.com tour list page with pagination.

    Args:
        url (str): The list page URL
        cookies_file (str): Optional path to cookies file for bypassing CAPTCHA
        save_cookies (str): Optional path to save cookies after successful load
        headless (bool): Whether to run browser in headless mode

    Returns:
        list: List of all product IDs
    """
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=headless)
        context = await browser.new_context(
            viewport={'width': 375, 'height': 812},  # Mobile viewport
            user_agent='Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.5 Mobile/15E148 Safari/604.1'
        )
        
        # Load cookies if provided
        if cookies_file:
            try:
                with open(cookies_file, 'r') as f:
                    cookies = json.load(f)
                    await context.add_cookies(cookies)
                    print("✓ Cookies loaded")
            except Exception as e:
                print(f"⚠ Could not load cookies: {e}")
        page = await context.new_page()

        print(f"Loading: {url}")
        await page.goto(url, wait_until="domcontentloaded", timeout=60000)
        await page.wait_for_timeout(3000)
        
        # Close any popup that might appear (coupon popup, install popup, etc.)
        try:
            # Try to close common popup close buttons
            await page.click('[class*="close"], [class*="Close"], [aria-label="close"], [aria-label="Close"]', timeout=3000)
            print("✓ Closed popup")
            await page.wait_for_timeout(1000)
        except:
            pass  # No popup or close button not found
        
        # Check if we're on a verification page
        current_url = page.url
        if 'verify.trip.com' in current_url or 'verification' in current_url.lower():
            print("⚠️  VERIFICATION PAGE DETECTED!")
            print("   Waiting for redirect...")
            
            # Wait for the page to redirect away from verification (with timeout)
            max_wait = 60  # 60 seconds max
            waited = 0
            while ('verify.trip.com' in page.url or 'verification' in page.url.lower()) and waited < max_wait:
                await page.wait_for_timeout(2000)
                waited += 2
                if waited % 10 == 0:
                    print(f"   Waiting for verification to complete... ({waited}s)")
            
            if 'verify.trip.com' in page.url or 'verification' in page.url.lower():
                print("✗ Verification timeout - still on verification page")
                await browser.close()
                return []
            
            print("✓ Verification complete! Continuing...")
            await page.wait_for_timeout(3000)
            
            # Save cookies after successful verification if save_cookies is provided
            if save_cookies:
                try:
                    cookies = await context.cookies()
                    with open(save_cookies, 'w') as f:
                        json.dump(cookies, f)
                    print(f"✓ Cookies saved to {save_cookies}")
                except Exception as e:
                    print(f"⚠ Could not save cookies: {e}")

        all_product_ids = set()
        scroll_count = 0
        max_scrolls = 50  # Safety limit for scrolling
        no_new_content_count = 0

        print("Starting scroll-based extraction...")

        while scroll_count < max_scrolls:
            # Dismiss any popup periodically
            try:
                await page.evaluate('''() => {
                    const popup = document.querySelector('#ibu_tcp_h5_install_popup, [class*="popup"], [class*="modal"]');
                    if (popup) popup.remove();
                }''')
            except:
                pass

            # Extract product IDs from current page
            links = await page.evaluate('''() => {
                const links = document.querySelectorAll('a[href*="/things-to-do/detail/"]');
                return Array.from(links).map(a => a.href);
            }''')

            current_count = len(all_product_ids)
            for link in links:
                match = re.search(r'/things-to-do/detail/(\d+)', link)
                if match:
                    all_product_ids.add(match.group(1))

            new_count = len(all_product_ids)
            print(f"  Scroll {scroll_count + 1}: Found {len(links)} links, total unique IDs: {new_count}")

            # Check if we got new content
            if new_count == current_count:
                no_new_content_count += 1
                print(f"  No new content (streak: {no_new_content_count})")
                if no_new_content_count >= 3:
                    print("  No new content for 3 consecutive scrolls - reached end")
                    break
            else:
                no_new_content_count = 0

            # Scroll to load more
            await page.evaluate('window.scrollTo(0, document.body.scrollHeight)')
            await page.wait_for_timeout(2000)
            scroll_count += 1

        await browser.close()

        return sorted(list(all_product_ids))

if __name__ == "__main__":
    import sys
    
    # Get URL from command line or use default (Delhi URL)
    if len(sys.argv) > 1:
        url = sys.argv[1]
    else:
        url = "https://us.trip.com/things-to-do/list?pagetype=city&keyword=delhi&pshowcode=all&kwdfrom=srch&ext-searchpage=1&lasttraceid=41aefe86-4871-f2dd-7eb7-170a48298296"
        print("No URL provided, using default Delhi URL")

    # Get output filename from command line or use default
    if len(sys.argv) > 2:
        output_file = sys.argv[2]
    else:
        output_file = 'delhi_product_ids.txt'

    # Get cookies file from command line (optional)
    cookies_file = None
    if len(sys.argv) > 3:
        cookies_file = sys.argv[3]
        print(f"Loading cookies from: {cookies_file}")

    # Get save cookies file from command line (optional)
    save_cookies = None
    if len(sys.argv) > 4:
        save_cookies = sys.argv[4]
        print(f"Will save cookies to: {save_cookies}")

    # Get headless mode from command line (optional, default True)
    headless = True
    if len(sys.argv) > 5 and sys.argv[5].lower() == 'false':
        headless = False
        print("Running with visible browser (headless=False)")

    print(f"Extracting ALL product IDs from: {url}")
    product_ids = asyncio.run(extract_all_product_ids(url, cookies_file, save_cookies, headless))

    print(f"\nTotal product IDs found: {len(product_ids)}")

    # Save to file
    with open(output_file, 'w') as f:
        f.write('\n'.join(product_ids))

    print(f"Saved to {output_file}")
