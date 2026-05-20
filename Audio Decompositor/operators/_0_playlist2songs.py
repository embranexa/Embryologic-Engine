def get_token():
    import os

    # pip install python-dotenv
    from dotenv import load_dotenv

    load_dotenv() 
    token = os.getenv('SPOTIFY_TOKEN')
    return token

token = get_token()

import requests

def fetch_web_api(endpoint, method='GET', body=None):
    url = f'https://api.spotify.com/{endpoint}'
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json'
    }
    if method == 'GET':
        response = requests.get(url, headers=headers)
    else:
        response = requests.request(method, url, headers=headers, json=body)
    response.raise_for_status()
    return response.json()

def get_playlists():
    user = 'redford'
    endpoint = f'https://api.spotify.com/v1/users/{user}/playlists'
    data = fetch_web_api(endpoint)
    name2id = {p['name']:p['id'] for p in data['items']}
    return name2id

def parse_track(track):
    track = track['item']

    artists = [a['name'] for a in track['artists']]
    artists = ','.join(artists)
    name = track['name']

    full_name = f'{artists} - {name}'
    return full_name

def get_tracks_from_playlists(playlist_name):

    name2id = get_playlists()
    playlist_id = name2id[playlist_name]
    endpoint = f'https://api.spotify.com/v1/playlists/{playlist_id}'
    data = fetch_web_api(endpoint)
    return data

def get_tracks_from_playlists_surrogate(playlist_name):

    import json
    from pathlib import Path

    DIR = Path('assets_frozen')

    data = json.load(open(DIR / f'{playlist_name}_raw.json','r'))

    return data

NUM_SONGS = 5

def main(playlist_name):
    # data = get_tracks_from_playlists(playlist_name)
    data = get_tracks_from_playlists_surrogate(playlist_name)

    track_data = data['items']['items']
    track_names = [parse_track(t) for t in track_data]

    # track_names = track_names[:NUM_SONGS]
    track_names = track_names[NUM_SONGS:NUM_SONGS+2]

    output_path = f'assets/1_songs.txt'
    with open(output_path, 'w') as f:
        f.write('\n'.join(track_names))

if __name__=='__main__':
    import sys
    playlist_name = sys.argv[1]

    main(playlist_name)