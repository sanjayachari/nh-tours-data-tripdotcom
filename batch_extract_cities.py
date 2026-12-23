#!/usr/bin/env python3
"""
Batch extract product IDs for all Indian cities
"""

import asyncio
import json
import sys
from extract_all_product_ids import extract_all_product_ids

async def batch_extract_cities(cities_file='indian_cities.json'):
    """Extract product IDs for all cities in the list"""
    
    with open(cities_file, 'r') as f:
        cities = json.load(f)
    
    results = []
    
    for city in cities:
        if city.get('scraped'):
            print(f"\n⏭️  Skipping {city['name']} (already scraped)")
            continue
        
        print(f"\n{'='*60}")
        print(f"📍 Processing: {city['name']}")
        print(f"{'='*60}")
        
        try:
            product_ids = await extract_all_product_ids(
                city['url'],
                headless=True
            )
            
            # Save to file
            with open(city['output_file'], 'w') as f:
                f.write('\n'.join(product_ids))
            
            result = {
                'name': city['name'],
                'product_count': len(product_ids),
                'output_file': city['output_file'],
                'status': 'success'
            }
            results.append(result)
            
            print(f"✅ {city['name']}: {len(product_ids)} product IDs saved to {city['output_file']}")
            
            # Update cities file to mark as scraped
            city['scraped'] = True
            with open(cities_file, 'w') as f:
                json.dump(cities, f, indent=2)
            
            # Wait before next request
            await asyncio.sleep(3)
            
        except Exception as e:
            print(f"❌ {city['name']}: Error - {e}")
            results.append({
                'name': city['name'],
                'status': 'error',
                'error': str(e)
            })
    
    # Print summary
    print(f"\n{'='*60}")
    print("📊 SUMMARY")
    print(f"{'='*60}")
    for r in results:
        if r['status'] == 'success':
            print(f"✅ {r['name']}: {r['product_count']} IDs")
        else:
            print(f"❌ {r['name']}: {r.get('error', 'Unknown error')}")
    
    return results

if __name__ == "__main__":
    cities_file = sys.argv[1] if len(sys.argv) > 1 else 'indian_cities.json'
    asyncio.run(batch_extract_cities(cities_file))
