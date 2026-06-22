import json


def postprocess_name(s):
    return s.replace('.', '')

def harvest_url(search,surrogate=False):

    if surrogate:
        data = {
            'result':[
                {
                    'link':f'youtube/{search}-0.com',
                    'title':f'{search}-0'
                }
            ]
        }
    else:
        videosSearch = VideosSearch(search, limit = 1)
        data = videosSearch.result()

    if len(data['result']):
        result = data['result'][0]
        url = result['link']
        title = result['title']
    else:
        url,title = ['DNE']*2

    return {
        'url':url,
        'title':postprocess_name(title)
    }

def main(query_strings,surrogate=False):

    songs2urls = {k:harvest_url(k,surrogate) for k in query_strings}

    container_path = 'assets/2_urls.json'

    json.dump(songs2urls,open(container_path,'w'))

if __name__=='__main__':
    import sys
    args = sys.argv[1:]

    if args[0] == '--surrogate':
        query_strings = args[1:]
        surrogate=True
    else:
        query_strings = args
        surrogate=False
        from youtubesearchpython import VideosSearch

    main(query_strings,surrogate)