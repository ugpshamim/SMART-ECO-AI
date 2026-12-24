const fileInput=document.getElementById('fileInput');
const browseBtn=document.getElementById('browseBtn');
const previewImage=document.getElementById('previewImage');
const emptyState=document.getElementById('emptyState');
const detectBtn=document.getElementById('detectBtn');
const inputMessage=document.getElementById('inputMessage');
const cameraBox=document.getElementById('cameraBox');
const cameraVideo=document.getElementById('cameraVideo');
const dropzone=document.getElementById('dropzone');
let selectedFile=null, cameraStream=null, currentResult=null;

const demoRules=[
 {keys:['plastic','bottle','cup','bag','wrapper','container','styrofoam'],name:'Plastic item (demo)',group:'Plastic',stream:'BLUE',bin:'BLUE · DRY WASTE',advice:'Keep it dry. Check local collection rules and whether the item is recyclable.',note:'Check cleanliness & local rules',desc:'The demo recognizer matched a plastic-related sample.'},
 {keys:['paper','cardboard','newspaper','magazine','box'],name:'Paper / cardboard (demo)',group:'Paper',stream:'BLUE',bin:'BLUE · DRY WASTE',advice:'Keep paper dry and separate from food-contaminated items.',note:'Keep clean and dry',desc:'The demo recognizer matched a paper-related sample.'},
 {keys:['food','organic','peel','eggshell','tea','coffee'],name:'Organic food waste (demo)',group:'Organic',stream:'GREEN',bin:'GREEN · WET WASTE',advice:'Place biodegradable food waste in wet waste collection where available.',note:'Wet / biodegradable',desc:'The demo recognizer matched an organic-related sample.'},
 {keys:['can','metal','aluminum','steel'],name:'Metal container (demo)',group:'Metal',stream:'BLUE',bin:'BLUE · DRY WASTE',advice:'Empty the container and follow your local dry-waste collection rules.',note:'Check local recycling',desc:'The demo recognizer matched a metal-related sample.'},
 {keys:['glass','jar'],name:'Glass item (demo)',group:'Glass',stream:'BLUE',bin:'BLUE · DRY WASTE',advice:'Handle carefully. Follow local glass collection instructions.',note:'Handle carefully',desc:'The demo recognizer matched a glass-related sample.'},
 {keys:['battery','bulb','medicine','electronic','e-waste'],name:'Special care waste (demo)',group:'Special care',stream:'SPECIAL',bin:'SPECIAL CARE · LOCAL COLLECTION',advice:'Do not mix with ordinary wet or dry waste. Find a dedicated collection point.',note:'Dedicated collection',desc:'The demo recognizer matched a special-care-related sample.'},
 {keys:['diaper','sanitary','pad'],name:'Sanitary waste (demo)',group:'Sanitary',stream:'SANITARY',bin:'SANITARY · SEPARATE',advice:'Wrap securely and hand over according to local sanitary-waste instructions.',note:'Separate & wrap',desc:'The demo recognizer matched a sanitary-related sample.'}
];
function showFile(file){
 if(!file||!file.type.startsWith('image/')){inputMessage.textContent='Please choose a valid image file.';return;}
 selectedFile=file; const url=URL.createObjectURL(file);previewImage.src=url;
 previewImage.classList.remove('hidden');emptyState.classList.add('hidden');document.getElementById('removeImage').classList.remove('hidden');
 detectBtn.disabled=false;inputMessage.textContent='Image ready. Press Detect waste for a demo result.';
 cameraBox.classList.add('hidden');dropzone.classList.remove('hidden');
}
browseBtn.addEventListener('click',()=>fileInput.click());
document.getElementById('uploadTab').addEventListener('click',()=>{stopCamera();document.getElementById('uploadTab').classList.add('active');document.getElementById('cameraTab').classList.remove('active');dropzone.classList.remove('hidden');cameraBox.classList.add('hidden');});
fileInput.addEventListener('change',e=>showFile(e.target.files[0]));
dropzone.addEventListener('dragover',e=>{e.preventDefault();dropzone.classList.add('dragging')});
dropzone.addEventListener('dragleave',()=>dropzone.classList.remove('dragging'));
dropzone.addEventListener('drop',e=>{e.preventDefault();dropzone.classList.remove('dragging');showFile(e.dataTransfer.files[0])});
document.getElementById('removeImage').addEventListener('click',clearImage);
function clearImage(){selectedFile=null;previewImage.src='';previewImage.classList.add('hidden');emptyState.classList.remove('hidden');document.getElementById('removeImage').classList.add('hidden');detectBtn.disabled=true;fileInput.value='';}
async function startCamera(){
 try{stopCamera();cameraStream=await navigator.mediaDevices.getUserMedia({video:{facingMode:{ideal:'environment'}},audio:false});cameraVideo.srcObject=cameraStream;cameraBox.classList.remove('hidden');dropzone.classList.add('hidden');document.getElementById('cameraTab').classList.add('active');document.getElementById('uploadTab').classList.remove('active');inputMessage.textContent='Camera is active. Capture a photo to detect.';}
 catch(err){inputMessage.textContent='Camera access failed. Allow permission and use HTTPS/localhost, or upload an image.';}
}
function stopCamera(){if(cameraStream){cameraStream.getTracks().forEach(t=>t.stop());cameraStream=null;}cameraVideo.srcObject=null;}
document.getElementById('cameraTab').addEventListener('click',startCamera);
document.getElementById('stopCameraBtn').addEventListener('click',()=>{stopCamera();cameraBox.classList.add('hidden');dropzone.classList.remove('hidden');});
document.getElementById('captureBtn').addEventListener('click',()=>{if(!cameraVideo.videoWidth)return;const canvas=document.createElement('canvas');canvas.width=cameraVideo.videoWidth;canvas.height=cameraVideo.videoHeight;canvas.getContext('2d').drawImage(cameraVideo,0,0);canvas.toBlob(blob=>{showFile(new File([blob],'camera-capture.jpg',{type:'image/jpeg'}));stopCamera();},'image/jpeg',.92);});
function demoPredict(file){
 const filename=file.name.toLowerCase();let rule=demoRules.find(r=>r.keys.some(k=>filename.includes(k)));
 if(!rule)rule={name:'Unknown waste (demo)',group:'Unknown',stream:'UNKNOWN',bin:'NEEDS REVIEW',advice:'The demo cannot determine the item from its filename. This is not a visual AI prediction.',note:'Ask for review',desc:'No matching demo keyword found. Real image recognition is not connected yet.'};
 return rule;
}
detectBtn.addEventListener('click',()=>{
 if(!selectedFile)return;
 currentResult=demoPredict(selectedFile);
 document.getElementById('resultEmpty').classList.add('hidden');document.getElementById('resultContent').classList.remove('hidden');
 document.getElementById('wrongBin').classList.remove('hidden');
 document.getElementById('wasteName').textContent=currentResult.name;
 document.getElementById('confidence').textContent='DEMO · Not AI';
 document.getElementById('resultDescription').textContent=currentResult.desc;
 document.getElementById('binName').textContent=currentResult.bin;
 document.getElementById('binAdvice').textContent=currentResult.advice;
 document.getElementById('materialGroup').textContent=currentResult.group;
 document.getElementById('sortingNote').textContent=currentResult.note;
 document.getElementById('binCard').style.background=currentResult.stream==='GREEN'?'#eaf8ef':currentResult.stream==='BLUE'?'#eaf2ff':'#fff5e5';
 document.getElementById('binName').style.color=currentResult.stream==='GREEN'?'#20804b':currentResult.stream==='BLUE'?'#1f57ba':'#96621c';
 document.getElementById('binFeedback').textContent='Select a bin to check.';
});
function beep(){try{const AudioContext=window.AudioContext||window.webkitAudioContext;if(!AudioContext)return;const ctx=new AudioContext();const osc=ctx.createOscillator(),gain=ctx.createGain();osc.type='sine';osc.frequency.value=880;gain.gain.setValueAtTime(.001,ctx.currentTime);gain.gain.exponentialRampToValueAtTime(.18,ctx.currentTime+.02);gain.gain.exponentialRampToValueAtTime(.001,ctx.currentTime+.22);osc.connect(gain);gain.connect(ctx.destination);osc.start();osc.stop(ctx.currentTime+.23);}catch(e){console.log('Audio unavailable',e);}}
document.querySelectorAll('.bin-choices button').forEach(btn=>btn.addEventListener('click',()=>{
 if(!currentResult){document.getElementById('binFeedback').textContent='Detect an image first.';return;}
 const chosen=btn.dataset.bin,expected=currentResult.stream;
 if(expected==='UNKNOWN'){document.getElementById('binFeedback').textContent='⚠️ This item needs review. No correct bin is confirmed.';beep();return;}
 if(chosen===expected){document.getElementById('binFeedback').textContent='✅ Correct demo choice. No beep.';}
 else{document.getElementById('binFeedback').textContent='🔔 Wrong demo bin! Please choose '+currentResult.bin+'.';beep();}
}));
document.getElementById('soundTest').addEventListener('click',beep);
document.getElementById('resetBtn').addEventListener('click',()=>{stopCamera();clearImage();document.getElementById('resultEmpty').classList.remove('hidden');document.getElementById('resultContent').classList.add('hidden');document.getElementById('wrongBin').classList.add('hidden');currentResult=null;inputMessage.textContent='Select an image to begin. Current version uses clearly marked demo predictions.';});
