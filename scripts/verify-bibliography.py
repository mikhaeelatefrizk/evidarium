"""Check exported files with independent RIS/BibTeX readers, not Evidarium's parser.

Test-only dependencies: rispy==0.9.0, bibtexparser==1.4.3.
"""
import argparse, importlib.metadata, json, subprocess
from pathlib import Path
import rispy, bibtexparser
ROOT=Path(__file__).resolve().parents[1]
CASES=[
    {'id':'journal','type':'article-journal','title':'A measured result','author':[{'family':'Rizk','given':'Mikhaeel'},{'literal':'Research consortium'}],'issued':{'date-parts':[[2024,6,12]]},'container-title':'Journal of Test Evidence','volume':'12','issue':'2','page':'10-18','DOI':'10.1234/example','ISSN':'1234-5678'},
    {'id':'book','type':'book','title':'Methods & uncertainty','author':[{'family':'van Example','given':'A'}],'issued':{'date-parts':[[2023]]},'publisher':'Research Press','ISBN':'9781234567890','edition':'Second','publisher-place':'Cairo'},
    {'id':'unicode','type':'article-journal','title':'Δ effects: étude and measured changes','author':[{'literal':'مجموعة البحث'}],'issued':{'date-parts':[[2022]]},'DOI':'10.1234/unicode'},
    {'id':'chapter','type':'chapter','title':'Study design','container-title':'Study handbook','author':[{'family':'Example','given':'Eli','suffix':'Jr.'}],'issued':{'date-parts':[[2025]]}},
    {'id':'conference','type':'paper-conference','title':'Measuring uncertainty','ISBN':'978-0-306-40615-7','container-title':'Proceedings of the Methods Forum','author':[{'literal':'Research team'}],'issued':{'date-parts':[[2024]]}},
    {'id':'thesis','type':'thesis','title':'دراسة مستقلة','genre':"Master's thesis",'author':[{'literal':'باحث'}],'issued':{'date-parts':[[2021]]}},
    {'id':'unspecified','type':'thesis','title':'Thesis with unknown degree','author':[{'literal':'A. Researcher'}],'issued':{'date-parts':[[2020]]}},
    {'id':'report','type':'report','title':'Annual results','publisher':'Review Council','author':[{'literal':'Research team'}],'issued':{'date-parts':[[2023]]}}
]
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output');args=parser.parse_args()
    code="""
    import {parseReferences,exportReferences} from './lib/references.mjs';
    let raw='';
    for await (const chunk of process.stdin) raw+=chunk;
    const ids=['a-b','ab','ab2','AB','chapter','thesis','untitled','report'];
    const withId=(s,i)=>({...s,id:ids[i]});
    const records=parseReferences(raw,'csl-json').records.map(withId);
    const ris=exportReferences(records,'ris');
    const round=parseReferences(ris,'ris').records.map(withId);
    process.stdout.write(JSON.stringify({
        ris,bib:exportReferences(records,'bibtex'),csl:exportReferences(records,'csl-json'),
        fromRis:exportReferences(round,'bibtex')
    }));
    """
    actual=json.loads(subprocess.check_output(['node','--input-type=module','-e',code],input=json.dumps(CASES),text=True,encoding='utf-8',cwd=ROOT))
    ris=rispy.loads(actual['ris']);bib=bibtexparser.loads(actual['bib']).entries;csldata=json.loads(actual['csl'])
    from_ris=bibtexparser.loads(actual['fromRis']).entries
    assert len(ris)==len(bib)==len(csldata)==len(from_ris)==len(CASES)==8
    for entries in (bib,from_ris):
        assert len({item['ID'].casefold() for item in entries})==len(entries)
        assert entries[0]['ID']=='evab' and entries[2]['ID']=='evab2'
        assert entries[3]['author']=='Example, Jr., Eli'
        assert entries[4]['isbn']==CASES[4]['ISBN'] and 'issn' not in entries[4]
        assert entries[0]['issn']==CASES[0]['ISSN'] and 'isbn' not in entries[0]
        assert entries[5]['howpublished']==CASES[5]['genre']
        assert entries[6]['howpublished']=='Thesis'
    assert ris[3]['authors']==['Example, Eli, Jr.']
    assert ris[4]['issn']==CASES[4]['ISBN']  # rispy calls the shared SN tag issn.
    assert ris[5]['type_of_work']==CASES[5]['genre']
    assert 'type_of_work' not in ris[6]
    for i,original in enumerate(CASES):
        assert ris[i]['title']==original['title']
        assert csldata[i]['author']==original['author']
        assert str(original['issued']['date-parts'][0][0])==str(ris[i]['year'])==bib[i]['year']
    assert ris[0]['authors']==['Rizk, Mikhaeel','Research consortium']
    assert ris[0]['doi']=='10.1234/example' and bib[0]['doi']=='10.1234/example'
    assert ris[1]['type_of_reference']=='BOOK' and bib[1]['ENTRYTYPE']=='book'
    assert ris[1]['issn']=='9781234567890' # RIS SN is a shared identifier tag; rispy names it issn.
    assert bib[0]['title']==CASES[0]['title'] and bib[2]['title']==CASES[2]['title']
    assert 'Research consortium' in bib[0]['author']
    assert bib[0]['journal']==CASES[0]['container-title']
    assert bib[0]['issn']==CASES[0]['ISSN']
    assert bib[1]['isbn']==CASES[1]['ISBN']
    assert bib[1]['edition']==CASES[1]['edition'] and bib[1]['address']==CASES[1]['publisher-place']
    for i,kind in [(3,'incollection'),(4,'inproceedings')]:
        assert bib[i]['ENTRYTYPE']==kind
        assert bib[i]['booktitle']==CASES[i]['container-title'] and 'journal' not in bib[i]
    assert bib[3]['author']=='Example, Jr., Eli'
    assert csldata[5]['genre']==CASES[5]['genre']
    for i,label in [(5,CASES[5]['genre']),(6,'Thesis')]:
        assert bib[i]['ENTRYTYPE']=='misc' and bib[i]['howpublished']==label
        assert ris[i]['type_of_reference']=='THES'
    assert bib[7]['ENTRYTYPE']=='techreport' and bib[7]['institution']==CASES[7]['publisher']
    report={'status':'passed','cases':len(CASES),'readers':{p:importlib.metadata.version(p) for p in ['rispy','bibtexparser']},'checks':['RIS independently parsed with expected authors, titles, dates, DOI and book type','BibTeX independently parsed with expected entry count, authors, titles, dates, DOI and book type','CSL structured author data preserved'],'scope':'Bounded interchange fixtures. Not a Zotero/EndNote browser test, exhaustive format conformance, or journal-style validation.'}
    report['checks'].append('BibTeX containers, identifiers, author suffix, report institution and thesis labels preserved')
    report['checks'].append('Distinct citation keys and RIS to BibTeX suffix, identifier and thesis round trips')
    if args.output:Path(args.output).write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))
if __name__=='__main__':main()
