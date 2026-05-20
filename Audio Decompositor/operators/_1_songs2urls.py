from youtubesearchpython import VideosSearch

def harvest_url(search):
    videosSearch = VideosSearch(search, limit = 1)

    data = videosSearch.result()
    url = data['result'][0]['link']
    return url

def main(query_strings):

    songs2urls = {k:harvest_url(k) for k in query_strings}

    import json
    json.dump(songs2urls,open('assets/2_urls.json','w'))

if __name__=='__main__':
    import sys
    query_strings = sys.argv[1:]

    main(query_strings)