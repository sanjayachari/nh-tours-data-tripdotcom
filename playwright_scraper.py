#!/usr/bin/env python3
"""
Trip.com Playwright-Based Multi-Stage Scraper

This scraper uses Playwright to bypass anti-scraping measures and extract complete tour data.

STAGE ARCHITECTURE:
===================

STAGE 1: Extract Embedded JSON from HTML (Stage 1 - Working)
-----------------------------------------------------------
Purpose: Extract basic product info from __NEXT_DATA__ in HTML
Success Rate: HIGH (no anti-bot measures)
Data Extracted:
  - product_id, title, sub_name
  - view_tags, flags
  - packages (without prices)
  - tag_info, usage_time_limit
  - refund_policy
  - comment_count, average_score
  - sales_volume
  - vendor_info, city_info
  - media_info (images)
  - main_package_infos
  - price_info
  - category_property
  - faq

STAGE 2: Intercept getProductInfo API via Playwright (NEW)
-----------------------------------------------------------
Purpose: Intercept the getProductInfo API call to get detailed data
Success Rate: HIGH (Playwright bypasses anti-bot measures)
Data Extracted:
  - productDescription (full HTML description)
  - itinerary (detailed itinerary with times)
  - itineraryClauseInfos (highlights, inclusions, exclusions)
  - productClauseInfo (additional clause info)
  - addInfos (additional info)
  - extendInfos (extended info)
  - relationPoiInfos (related POIs)
  - resourceInfos (resource details)
  - packageInfos (detailed package info)
  - productConfigInfos (product config)

STAGE 3: Intercept getProductPriceCalendar API via Playwright (NEW)
--------------------------------------------------------------------
Purpose: Intercept the getProductPriceCalendar API to get pricing data
Success Rate: HIGH (Playwright bypasses anti-bot measures)
Data Extracted:
  - datePriceInfos (pricing by date)
  - package pricing details
  - stock information
  - sale properties with prices

STAGE 4: DOM Extraction Fallback (NEW)
---------------------------------------
Purpose: Extract data from rendered HTML if APIs fail
Success Rate: MEDIUM (depends on page structure)
Data Extracted:
  - Highlights from DOM
  - Itinerary from DOM
  - Inclusions/Exclusions from DOM
  - Notes and additional info from DOM

"""

import asyncio
import json
import time
from playwright.async_api import async_playwright


# ============================================================================
# STAGE 1: Extract Embedded JSON from HTML (COPY & PASTE READY)
# ============================================================================

async def stage1_extract_embedded_json_no_nav(page):
    """
    STAGE 1: Extract embedded JSON data from the page (assumes page is already loaded).
    
    This function extracts the __NEXT_DATA__ JSON which contains basic product info,
    images, packages (without prices), etc.
    
    Args:
        page (Playwright Page): The Playwright page object (already navigated)
        
    Returns:
        dict: Extracted data from embedded JSON, or None if failed
    """
    try:
        # Extract embedded JSON from page
        embedded_data = await page.evaluate('''() => {
            // Find all script tags
            const scripts = document.querySelectorAll('script');
            
            for (const script of scripts) {
                const text = script.textContent;
                if (text && text.includes('props') && text.includes('pageProps')) {
                    try {
                        const data = JSON.parse(text);
                        if (data.props && data.props.pageProps) {
                            return data;
                        }
                    } catch (e) {
                        continue;
                    }
                }
            }
            return null;
        }''')
        
        if not embedded_data:
            print("      ✗ No embedded JSON found in page")
            return None
        
        # Extract data from JSON
        extracted = await page.evaluate('''(data) => {
            try {
                const pageModel = data.props.pageProps.initialState.__STATE_MAP__.PageModel;
                const ds = pageModel.ds || {};
                const productInfoList = ds.getProductInfo || [];
                
                if (!productInfoList.length) return null;
                
                const productInfo = productInfoList[0];
                const basicInfo = productInfo.basicInfo || {};
                
                return {
                    product_id: productInfo.productId,
                    title: basicInfo.productName,
                    sub_name: basicInfo.subName || '',
                    view_tags: basicInfo.viewTags || [],
                    flags: basicInfo.flags || [],
                    packages: basicInfo.packages || [],
                    tag_info: productInfo.tagInfo || {},
                    usage_time_limit: productInfo.usageTimeLimit || {},
                    refund_policy: productInfo.refundPolicy || {},
                    comment_count: productInfo.commentInfo?.commentCount || 0,
                    average_score: productInfo.commentInfo?.averageScore || 0,
                    sales_volume: productInfo.salesVolume || {},
                    vendor_info: productInfo.vendorInfo || {},
                    city_info: productInfo.cityInfo || {},
                    media_info: productInfo.mediaInfo || {},
                    main_package_infos: productInfo.mainPackageInfos || [],
                    price_info: productInfo.priceInfo || {},
                    category_property: productInfo.categoryProperty || {},
                    faq: productInfo.answerQuestions || []
                };
            } catch (e) {
                return { error: e.message };
            }
        }''', embedded_data)
        
        # Extract images from media info
        if extracted and extracted.get('media_info'):
            img_infos = extracted['media_info'].get('imgInfos', [])
            extracted['images'] = [img.get('rawImgUrl') for img in img_infos if img.get('rawImgUrl')]
        
        if extracted and 'error' not in extracted:
            return extracted
        else:
            print(f"      ✗ Extraction failed: {extracted.get('error', 'Unknown error')}")
            return None
        
    except Exception as e:
        print(f"      ✗ Error: {e}")
        return None


async def stage1_extract_embedded_json(page, product_id):
    """
    STAGE 1: Extract embedded JSON data from the detail page HTML (with navigation).
    
    This function navigates to the page and extracts the __NEXT_DATA__ JSON
    which contains basic product info, images, packages (without prices), etc.
    
    Args:
        page (Playwright Page): The Playwright page object
        product_id (str): The product ID to scrape
        
    Returns:
        dict: Extracted data from embedded JSON, or None if failed
    """
    url = f'https://us.trip.com/m/things-to-do/detail/{product_id}?locale=en-US&curr=INR'
    
    try:
        # Navigate to the page
        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
        await page.wait_for_timeout(2000)  # Wait for content to load
        
        return await stage1_extract_embedded_json_no_nav(page)
        
    except Exception as e:
        print(f"      ✗ Error: {e}")
        return None


# ============================================================================
# STAGE 4: DOM Extraction Fallback (COPY & PASTE READY)
# ============================================================================

async def stage4_dom_extraction_no_nav(page):
    """
    STAGE 4: Extract data from rendered HTML as fallback (assumes page is already loaded).
    
    This function extracts data directly from the DOM if APIs fail.
    
    Args:
        page (Playwright Page): The Playwright page object (already navigated)
        
    Returns:
        dict: Scraped rendered content, or None if failed
    """
    try:
        await page.wait_for_timeout(1000)  # Wait for content to render
        
        # Extract data from rendered page
        data = await page.evaluate('''() => {
            const result = {
                title: '',
                highlights: [],
                itinerary: [],
                inclusions: [],
                exclusions: [],
                notes: '',
                how_to_use: '',
                description: ''
            };
            
            // Get title
            const titleEl = document.querySelector('h1, h2, .title, [class*="title"]');
            if (titleEl) result.title = titleEl.textContent.trim();
            
            // Get description
            const descEl = document.querySelector('[class*="description"], .product-description');
            if (descEl) result.description = descEl.innerHTML;
            
            // Try to find highlights section
            const highlightHeaders = Array.from(document.querySelectorAll('h2, h3, [class*="highlight"]'))
                .filter(el => el.textContent.toLowerCase().includes('highlight'));
            
            if (highlightHeaders.length) {
                const section = highlightHeaders[0].nextElementSibling;
                if (section) {
                    const items = section.querySelectorAll('li, p, [class*="item"]');
                    result.highlights = Array.from(items).map(el => el.textContent.trim());
                }
            }
            
            // Try to find itinerary section
            const itineraryHeaders = Array.from(document.querySelectorAll('h2, h3, [class*="itinerary"]'))
                .filter(el => el.textContent.toLowerCase().includes('itinerary'));
            
            if (itineraryHeaders.length) {
                const section = itineraryHeaders[0].parentElement;
                const items = section.querySelectorAll('li, [class*="itinerary-item"]');
                result.itinerary = Array.from(items).map(el => el.textContent.trim());
            }
            
            return result;
        }''')
        
        if data and (data.get('title') or data.get('highlights') or data.get('description')):
            return data
        else:
            print("      ✗ No data extracted from DOM")
            return None
            
    except Exception as e:
        print(f"      ✗ Error: {e}")
        return None


async def stage4_dom_extraction(page, product_id):
    """
    STAGE 4: Extract data from rendered HTML as fallback (with navigation).
    
    This function extracts data directly from the DOM if APIs fail.
    
    Args:
        page (Playwright Page): The Playwright page object
        product_id (str): The product ID to scrape
        
    Returns:
        dict: Scraped rendered content, or None if failed
    """
    url = f'https://us.trip.com/m/things-to-do/detail/{product_id}?locale=en-US&curr=INR'
    
    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
        await page.wait_for_timeout(3000)  # Wait for content to render
        
        return await stage4_dom_extraction_no_nav(page)
            
    except Exception as e:
        print(f"      ✗ Error: {e}")
        return None


# ============================================================================
# MAIN ORCHESTRATION FUNCTION (COPY & PASTE READY)
# ============================================================================

async def scrape_complete_tour_with_playwright(product_id, cookies_file=None, headless=True):
    """
    Main function to scrape complete tour data using Playwright with all stages.
    
    This function tries each stage in order:
    1. Extract embedded JSON from HTML (basic info, images)
    2. Intercept getProductInfo API (package details, inclusions/exclusions)
    3. Intercept getProductPriceCalendar API (pricing by date)
    4. Fallback to DOM extraction if APIs fail
    
    Args:
        product_id (str): The product ID to scrape
        cookies_file (str): Optional path to cookies file
        headless (bool): Whether to run browser in headless mode
        
    Returns:
        dict: Complete tour data, or None if all stages failed
    """
    print(f"\n🔍 Starting scrape for product {product_id}")
    
    async with async_playwright() as p:
        # Launch browser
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
                    print("   ✓ Cookies loaded")
            except Exception as e:
                print(f"   ⚠ Could not load cookies: {e}")
        
        page = await context.new_page()
        
        complete_data = {}
        
        # Set up API interception BEFORE navigating
        api_data_stage2 = {}
        api_data_stage3 = {}
        stage2_captured = asyncio.Event()
        stage3_captured = asyncio.Event()
        
        async def handle_product_info_route(route):
            """Handler for getProductInfo API"""
            response = await route.fetch()
            body = await response.body()
            try:
                data = json.loads(body.decode('utf-8'))
                if data.get('ResponseStatus', {}).get('Ack') == 'Success':
                    product_infos = data.get('productInfos', [])
                    if product_infos:
                        api_data_stage2['productInfos'] = product_infos[0]
                        api_data_stage2['full_response'] = data
                        stage2_captured.set()
            except:
                pass
            await route.fulfill(response=response)
        
        async def handle_price_calendar_route(route):
            """Handler for getProductPriceCalendar API"""
            response = await route.fetch()
            body = await response.body()
            try:
                data = json.loads(body.decode('utf-8'))
                if data.get('ResponseStatus', {}).get('Ack') == 'Success':
                    api_data_stage3['data'] = data.get('data', {})
                    api_data_stage3['full_response'] = data
                    stage3_captured.set()
            except:
                pass
            await route.fulfill(response=response)
        
        # Set up route interception for both APIs
        await page.route('**/restapi/soa2/21052/getProductInfo**', handle_product_info_route)
        await page.route('**/restapi/soa2/14580/getProductPriceCalendar**', handle_price_calendar_route)
        
        # Navigate to the page once (triggers both APIs)
        url = f'https://us.trip.com/m/things-to-do/detail/{product_id}?locale=en-US&curr=INR'
        print("   🌐 Navigating to page...")
        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
        await page.wait_for_timeout(3000)
        
        # Stage 1: Extract embedded JSON (already on page)
        print("   📦 Stage 1: Extracting embedded JSON from HTML...")
        stage1_data = await stage1_extract_embedded_json_no_nav(page)
        if stage1_data:
            complete_data.update(stage1_data)
            print(f"      ✓ Stage 1 Success - Got {len(stage1_data.get('images', []))} images, {len(stage1_data.get('packages', []))} packages")
        else:
            complete_data['stage1_failed'] = True
            print("      ✗ Stage 1 Failed")
        
        # Wait for Stage 2 API (with timeout)
        print("   📋 Stage 2: Waiting for getProductInfo API...")
        try:
            await asyncio.wait_for(stage2_captured.wait(), timeout=10.0)
            if api_data_stage2.get('productInfos'):
                pi = api_data_stage2['productInfos']
                stage2_data = {
                    'product_description': pi.get('productDescription', ''),
                    'itinerary': pi.get('itinerary', {}),
                    'itinerary_clause_infos': pi.get('itineraryClauseInfos', []),
                    'product_clause_info': pi.get('productClauseInfo', {}),
                    'add_infos': pi.get('addInfos', []),
                    'extend_infos': pi.get('extendInfos', {}),
                    'relation_poi_infos': pi.get('relationPoiInfos', []),
                    'resource_infos': pi.get('resourceInfos', []),
                    'package_infos': pi.get('packageInfos', []),
                    'product_config_infos': pi.get('productConfigInfos', {}),
                    'full_api_response': api_data_stage2.get('full_response', {})
                }
                complete_data['detailed_product_info'] = stage2_data
                print(f"      ✓ Stage 2 Success - Got detailed product info")
            else:
                complete_data['stage2_failed'] = True
                print("      ✗ Stage 2 Failed - No product info in API response")
        except asyncio.TimeoutError:
            complete_data['stage2_failed'] = True
            print("      ⚠ Stage 2 Timeout - API not called within 10s")
        
        # Try to trigger Stage 3 API by scrolling
        print("   💰 Stage 3: Triggering price calendar API...")
        await page.evaluate('''() => {
            window.scrollTo(0, document.body.scrollHeight / 2);
        }''')
        await page.wait_for_timeout(2000)
        
        # Try to find and click on a date/calendar element
        try:
            await page.click('[class*="calendar"], [class*="date"], [class*="price"]', timeout=3000)
            await page.wait_for_timeout(2000)
        except:
            pass  # Element may not exist, that's okay
        
        # Wait for Stage 3 API (with extended timeout)
        try:
            await asyncio.wait_for(stage3_captured.wait(), timeout=10.0)
            if api_data_stage3.get('data'):
                complete_data['price_calendar'] = api_data_stage3
                print(f"      ✓ Stage 3 Success - Got price calendar data")
            else:
                complete_data['stage3_failed'] = True
                print("      ✗ Stage 3 Failed - No data in API response")
        except asyncio.TimeoutError:
            complete_data['stage3_failed'] = True
            print("      ⚠ Stage 3 Timeout - API not called (may not be available)")
        
        # Unroute handlers
        await page.unroute('**/restapi/soa2/21052/getProductInfo**')
        await page.unroute('**/restapi/soa2/14580/getProductPriceCalendar**')
        
        # Stage 4: DOM extraction fallback if critical data is missing
        # Only fallback if stage2 failed (stage2 is more critical)
        if not complete_data.get('detailed_product_info'):
            print("   🔄 Stage 4: DOM extraction fallback...")
            stage4_data = await stage4_dom_extraction_no_nav(page)
            if stage4_data:
                complete_data['dom_data'] = stage4_data
                print(f"      ✓ Stage 4 Success - Got DOM data")
            else:
                complete_data['stage4_failed'] = True
                print("      ✗ Stage 4 Failed")
        
        await browser.close()
        
        return complete_data


# ============================================================================
# BATCH SCRAPING (COPY & PASTE READY)
# ============================================================================

async def scrape_multiple_tours_playwright(product_ids, cookies_file=None, headless=True, delay=2, output_file='agra_tours_complete_data.json', existing_data=None):
    """
    Scrape multiple tours using Playwright with the multi-stage approach.
    Saves data incrementally after each product to prevent data loss.
    
    Args:
        product_ids (list): List of product IDs to scrape
        cookies_file (str): Optional path to cookies file
        headless (bool): Whether to run browser in headless mode
        delay (int): Delay between requests in seconds
        output_file (str): Path to output JSON file for incremental saves
        existing_data (list): Existing data to combine with new scrapes (for resume capability)
        
    Returns:
        list: List of complete tour data for all products (new data only)
    """
    all_data = []
    start_time = time.time()
    
    print(f"\n🚀 Starting batch scrape of {len(product_ids)} products")
    print(f"📊 Progress will be updated after each product")
    print(f"💾 Data will be saved incrementally to: {output_file}")
    if existing_data:
        print(f"📂 Will combine with {len(existing_data)} existing products")
    print(f"⏱️  Started at: {time.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'='*70}\n")
    
    for i, product_id in enumerate(product_ids):
        product_start = time.time()
        
        print(f"\n{'='*70}")
        print(f"📍 [{i+1}/{len(product_ids)}] Processing Product ID: {product_id}")
        print(f"{'='*70}")
        
        data = await scrape_complete_tour_with_playwright(product_id, cookies_file, headless)
        
        product_time = time.time() - product_start
        
        if data:
            all_data.append(data)
            title = data.get('title', 'N/A')[:50] + '...' if len(data.get('title', '')) > 50 else data.get('title', 'N/A')
            print(f"\n✅ SUCCESS - Product {product_id}")
            print(f"   Title: {title}")
            print(f"   Images: {len(data.get('images', []))}")
            print(f"   Packages: {len(data.get('packages', []))}")
            print(f"   Stage 1: {'✓' if not data.get('stage1_failed') else '✗'}")
            print(f"   Stage 2: {'✓' if data.get('detailed_product_info') else '✗'}")
            print(f"   Stage 3: {'✓' if data.get('price_calendar') else '✗'}")
            print(f"   Time: {product_time:.1f}s")
            
            # Save incrementally after each successful scrape
            try:
                combined_data = (existing_data or []) + all_data
                with open(output_file, 'w', encoding='utf-8') as f:
                    json.dump(combined_data, f, indent=2, ensure_ascii=False)
                    f.flush()  # Ensure data is written to disk immediately
                print(f"   💾 Saved to {output_file} (total: {len(combined_data)} products)")
            except Exception as e:
                print(f"   ⚠ Failed to save: {e}")
        else:
            print(f"\n❌ FAILED - Product {product_id}")
            print(f"   All stages failed to extract data")
            print(f"   Time: {product_time:.1f}s")
        
        # Update progress summary
        progress = ((i + 1) / len(product_ids)) * 100
        elapsed = time.time() - start_time
        avg_time = elapsed / (i + 1)
        remaining = (len(product_ids) - i - 1) * avg_time
        eta = time.strftime('%H:%M:%S', time.gmtime(remaining))
        
        print(f"\n📈 Progress: {progress:.1f}% | Success Rate: {len(all_data)}/{i+1} ({len(all_data)/(i+1)*100:.1f}%)")
        print(f"⏱️  Avg Time: {avg_time:.1f}s | ETA: {eta}")
        
        # Add delay between requests
        if i < len(product_ids) - 1:
            print(f"\n⏳ Waiting {delay} seconds before next request...")
            for sec in range(delay, 0, -1):
                print(f"   {sec}...", end='\r', flush=True)
                await asyncio.sleep(1)
            print("   Starting next request...")
    
    total_time = time.time() - start_time
    return all_data


# ============================================================================
# USAGE EXAMPLE (COPY & PASTE READY)
# ============================================================================

if __name__ == "__main__":
    import sys
    import os
    
    print("Trip.com Playwright Multi-Stage Scraper")
    print("=" * 60)
    
    # Get product IDs file from command line or use default
    product_ids_file = sys.argv[1] if len(sys.argv) > 1 else "product_ids.txt"
    
    # Get output file from command line or use default
    output_file = sys.argv[2] if len(sys.argv) > 2 else "tours_complete_data.json"
    
    try:
        with open(product_ids_file, 'r') as f:
            product_ids = [line.strip() for line in f if line.strip()]
        
        # Load existing data if file exists (resume capability)
        existing_data = []
        scraped_ids = set()
        
        if os.path.exists(output_file):
            try:
                with open(output_file, 'r', encoding='utf-8') as f:
                    existing_data = json.load(f)
                    # Extract already scraped product IDs (convert to string for comparison)
                    scraped_ids = {str(d.get('product_id')) for d in existing_data if d and d.get('product_id')}
                    print(f"📂 Found existing data: {len(existing_data)} products already scraped")
                    print(f"   Skipping {len(scraped_ids)} already scraped IDs")
                    if scraped_ids:
                        print(f"   Existing IDs: {', '.join(sorted(scraped_ids)[:5])}{'...' if len(scraped_ids) > 5 else ''}")
            except Exception as e:
                print(f"⚠ Could not load existing data: {e}")
                existing_data = []
        
        # Filter out already scraped IDs
        remaining_ids = [pid for pid in product_ids if pid not in scraped_ids]
        
        if not remaining_ids:
            print(f"\n✅ All {len(product_ids)} products have already been scraped!")
            print(f"📁 Data is in: {output_file}")
            sys.exit(0)
        
        print(f"Loaded {len(product_ids)} product IDs from {product_ids_file}")
        print(f"Remaining to scrape: {len(remaining_ids)}")
        print(f"Starting batch scrape...\n")
        
        # Run the batch scraper with remaining IDs
        new_data = asyncio.run(scrape_multiple_tours_playwright(
            remaining_ids, 
            headless=True,  # Set to False to see browser
            delay=3,  # Delay between requests
            output_file=output_file,  # For incremental saves
            existing_data=existing_data  # Combine with existing data
        ))
        
        # Data is already saved incrementally, just read final state for summary
        with open(output_file, 'r', encoding='utf-8') as f:
            all_data = json.load(f)
        
        print(f"\n{'='*70}")
        print(f"🎉 BATCH SCRAPE COMPLETE!")
        print(f"{'='*70}")
        print(f"✅ Successfully scraped: {len(all_data)}/{len(product_ids)} products")
        print(f"📁 Data saved to: {output_file}")
        print(f"📊 File size: {len(json.dumps(all_data)) / 1024:.1f} KB")
        
        # Print detailed summary
        stage1_success = sum(1 for d in all_data if d and not d.get('stage1_failed'))
        stage2_success = sum(1 for d in all_data if d.get('detailed_product_info'))
        stage3_success = sum(1 for d in all_data if d.get('price_calendar'))
        stage4_used = sum(1 for d in all_data if d.get('dom_data'))
        
        print(f"\n📈 STAGE BREAKDOWN:")
        print(f"   Stage 1 (Basic Info): {stage1_success}/{len(all_data)} ({stage1_success/len(all_data)*100:.1f}%)")
        print(f"   Stage 2 (Detailed Info): {stage2_success}/{len(all_data)} ({stage2_success/len(all_data)*100:.1f}%)")
        print(f"   Stage 3 (Price Calendar): {stage3_success}/{len(all_data)} ({stage3_success/len(all_data)*100:.1f}%)")
        print(f"   Stage 4 (DOM Fallback): {stage4_used}/{len(all_data)} ({stage4_used/len(all_data)*100:.1f}%)")
        
        # List failed product IDs
        failed_ids = [pid for pid, data in zip(product_ids, all_data) if not data]
        if failed_ids:
            print(f"\n❌ FAILED PRODUCT IDs ({len(failed_ids)}):")
            for pid in failed_ids:
                print(f"   - {pid}")
        
        print(f"\n{'='*70}")
        
    except FileNotFoundError:
        print(f"✗ Error: {product_ids_file} not found")
        sys.exit(1)
    except Exception as e:
        print(f"✗ Error: {e}")
        sys.exit(1)
