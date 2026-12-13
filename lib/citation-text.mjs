// The writing desk supports fenced blocks and single-line backtick spans.
// Pair runs of equal length so a stray backtick cannot hide later citations.
function* proseRanges(line){
 const ticks=[...line.matchAll(/`+/g)],next=new Map(),closing=[];
 for(let i=ticks.length-1;i>=0;i--){
  const size=ticks[i][0].length;
  closing[i]=next.get(size);
  next.set(size,i);
 }
 let start=0;
 for(let i=0;i<ticks.length;i++){
  if(closing[i]===undefined)continue;
  yield [start,ticks[i].index];
  i=closing[i];
  start=ticks[i].index+ticks[i][0].length;
 }
 yield [start,line.length];
}

function findCitations(line){
 const matches=[];
 if(!line.includes('[S:')&&!line.includes('[F:'))return matches;
 for(const [start,end] of proseRanges(line)){
  for(const match of line.slice(start,end).matchAll(/\[([SF]):([^,[\]]+)(?:,([^[\]]*))?\]/g)){
   const [citation,kind,rawId,locator]=match,id=rawId.trim();
   if(id)matches.push({citation,kind,id,location:locator?.trim()||'',index:start+match.index});
  }
 }
 return matches;
}

/** Shared by presentation, interchange and citation checks. Keep original line endings. */
export function* citationLines(content){
 let fence='';
 for(const [raw,line,ending] of content.matchAll(/([^\r\n]*)(\r\n?|\n|$)/g)){
  if(!raw)break;
  const marker=line.match(/^ {0,3}(`{3,}|~{3,})(.*)$/);
  let type='prose';
  if(fence){
   if(marker&&marker[1].startsWith(fence)&&/^[ \t]*$/.test(marker[2])){
    type='close';
    fence='';
   }else type='code';
  }else if(marker&&(marker[1][0]==='~'||!marker[2].includes('`'))){
   type='open';
   fence=marker[1];
  }
  yield {line,ending,type,fence,citations:type==='prose'?findCitations(line):[]};
 }
}

/** Apply replacements only to complete tokens, once, in original reading order. */
export function formatCitationLine({line,citations},replace){
 if(!citations.length)return line;
 let start=0,result='';
 for(const match of citations){
  result+=line.slice(start,match.index)+replace(match);
  start=match.index+match.citation.length;
 }
 return result+line.slice(start);
}
