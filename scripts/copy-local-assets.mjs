import {copyFile,cp} from 'node:fs/promises';
await copyFile(new URL('../public/favicon.svg',import.meta.url),new URL('../dist-local/favicon.svg',import.meta.url));
for(const file of ['guide.html','guide-ar.html']){
 await copyFile(new URL('../public/'+file,import.meta.url),new URL('../dist-local/'+file,import.meta.url));
}

await cp(new URL('../public/examples',import.meta.url),new URL('../dist-local/examples',import.meta.url),{recursive:true});
