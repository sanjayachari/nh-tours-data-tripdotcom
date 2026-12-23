#!/usr/bin/env python3
"""
Simple Flask server for tour management with delete/restore functionality
"""

from flask import Flask, jsonify, request, send_from_directory
import json
import os
from pathlib import Path

app = Flask(__name__, static_folder='.', static_url_path='')

DATA_DIR = Path('scrap_done')
DELETED_DIR = Path('deleted')

# Create deleted directory if it doesn't exist
DELETED_DIR.mkdir(exist_ok=True)

def get_city_tours(city_name):
    """Helper to get all tours for a city (handles split files)"""
    tours = []
    
    # First check if single file exists (created after delete/restore)
    tours_file = DATA_DIR / f'{city_name}_tours.json'
    if tours_file.exists():
        with open(tours_file, 'r') as f:
            tours = json.load(f)
        return tours
    
    # Otherwise, load from split files for Delhi and Agra
    if city_name in ['delhi', 'agra']:
        for i in range(1, 4):
            part_file = DATA_DIR / f'{city_name}_tours_part{i}.json'
            if part_file.exists():
                with open(part_file, 'r') as f:
                    tours.extend(json.load(f))
    
    return tours

def save_city_tours(city_name, tours):
    """Helper to save tours (handles split files)"""
    # For Delhi and Agra, split into 3 parts
    if city_name in ['delhi', 'agra']:
        # Remove single file if it exists
        tours_file = DATA_DIR / f'{city_name}_tours.json'
        if tours_file.exists():
            tours_file.unlink()
        
        part_size = len(tours) // 3
        parts = [
            tours[:part_size],
            tours[part_size:part_size*2],
            tours[part_size*2:]
        ]
        
        for i, part in enumerate(parts, 1):
            part_file = DATA_DIR / f'{city_name}_tours_part{i}.json'
            with open(part_file, 'w') as f:
                json.dump(part, f)
    else:
        tours_file = DATA_DIR / f'{city_name}_tours.json'
        with open(tours_file, 'w') as f:
            json.dump(tours, f)

@app.route('/')
def index():
    return send_from_directory('.', 'index.html')

@app.route('/api/cities')
def get_cities():
    """Get list of all cities"""
    cities = []
    for f in DATA_DIR.glob('*_tours.json'):
        if 'part' not in f.name:  # Skip split files
            city_name = f.stem.replace('_tours', '')
            cities.append({'name': city_name, 'file': f.name})
    return jsonify(cities)

@app.route('/api/city/<city_name>')
def get_city_data(city_name):
    """Get all tours for a city (including deleted)"""
    deleted_file = DELETED_DIR / f'{city_name}_deleted.json'
    
    tours = get_city_tours(city_name)
    
    deleted = []
    if deleted_file.exists():
        with open(deleted_file, 'r') as f:
            deleted = json.load(f)
    
    return jsonify({
        'tours': tours,
        'deleted': deleted,
        'total': len(tours),
        'deleted_count': len(deleted)
    })

@app.route('/api/city/<city_name>/tours', methods=['GET'])
def get_tours(city_name):
    """Get active tours for a city"""
    tours = get_city_tours(city_name)
    return jsonify(tours)

@app.route('/api/city/<city_name>/deleted', methods=['GET'])
def get_deleted_tours(city_name):
    """Get deleted tours for a city"""
    deleted_file = DELETED_DIR / f'{city_name}_deleted.json'
    
    if deleted_file.exists():
        with open(deleted_file, 'r') as f:
            deleted = json.load(f)
        return jsonify(deleted)
    return jsonify([])

@app.route('/api/city/<city_name>/delete', methods=['POST'])
def delete_tour(city_name):
    """Move a tour to deleted file"""
    try:
        data = request.json
        tour_id = data.get('tour_id')
        
        if not tour_id:
            return jsonify({'error': 'tour_id required'}), 400
        
        deleted_file = DELETED_DIR / f'{city_name}_deleted.json'
        
        # Load current tours
        tours = get_city_tours(city_name)
        
        if not tours:
            return jsonify({'error': 'No tours found for city'}), 404
        
        # Find and remove the tour
        deleted_tour = None
        updated_tours = []
        for tour in tours:
            if tour.get('product_id') == tour_id:
                deleted_tour = tour
            else:
                updated_tours.append(tour)
        
        if not deleted_tour:
            return jsonify({'error': 'Tour not found'}), 404
        
        # Load existing deleted tours
        deleted_tours = []
        if deleted_file.exists():
            with open(deleted_file, 'r') as f:
                deleted_tours = json.load(f)
        
        # Add to deleted
        deleted_tours.append(deleted_tour)
        
        # Save updated files
        save_city_tours(city_name, updated_tours)
        
        with open(deleted_file, 'w') as f:
            json.dump(deleted_tours, f)
        
        return jsonify({
            'success': True,
            'tour_id': tour_id,
            'remaining': len(updated_tours),
            'deleted_count': len(deleted_tours)
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/city/<city_name>/restore', methods=['POST'])
def restore_tour(city_name):
    """Restore a deleted tour back to active list"""
    data = request.json
    tour_id = data.get('tour_id')
    
    if not tour_id:
        return jsonify({'error': 'tour_id required'}), 400
    
    deleted_file = DELETED_DIR / f'{city_name}_deleted.json'
    
    # Load current tours
    tours = get_city_tours(city_name)
    
    # Load deleted tours
    if not deleted_file.exists():
        return jsonify({'error': 'No deleted tours file'}), 404
    
    with open(deleted_file, 'r') as f:
        deleted_tours = json.load(f)
    
    # Find and restore the tour
    restored_tour = None
    updated_deleted = []
    for tour in deleted_tours:
        if tour['product_id'] == tour_id:
            restored_tour = tour
        else:
            updated_deleted.append(tour)
    
    if not restored_tour:
        return jsonify({'error': 'Tour not found in deleted list'}), 404
    
    # Add back to tours
    tours.append(restored_tour)
    
    # Save updated files
    save_city_tours(city_name, tours)
    
    with open(deleted_file, 'w') as f:
        json.dump(updated_deleted, f)
    
    return jsonify({
        'success': True,
        'tour_id': tour_id,
        'active_count': len(tours),
        'deleted_count': len(updated_deleted)
    })

if __name__ == '__main__':
    print("Starting server on http://localhost:5000")
    print("Open http://localhost:5000 in your browser")
    app.run(host='0.0.0.0', port=5000, debug=True)
