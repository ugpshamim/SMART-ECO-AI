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

// Real FastAPI model endpoint
const AI_API_URL='http://127.0.0.1:8000/predict'; // Local mode. For online hosting, replace with your Render URL ending /predict.

function getWasteStream(label,apiStream=''){
 const wetItems=['coffee_grounds','eggshells','food_waste','tea_bags'];
 if(wetItems.includes(label)) return 'GREEN';
 return 'BLUE';
}

function makeBinInfo(stream){
 if(stream==='GREEN') return {
  bin:'GREEN · WET WASTE',
  advice:'Keep biodegradable food waste separate. Follow your local municipal collection rules.',
  note:'Wet / biodegradable',
  desc:'Predicted by the connected AI image-classification model.'
 };
 return {
  bin:'BLUE · DRY WASTE',
  advice:'Keep dry waste separate. Clean and sort recyclable items where possible; local rules may differ.',
  note:'Dry waste · Check local rules',
  desc:'Predicted by the connected AI image-classification model.'
 };
}

function showFile(file){
 if(!file||!file.type.startsWith('image/')){
  inputMessage.textContent='Please choose a valid image file.';
  return;
 }
 selectedFile=file;
 const url=URL.createObjectURL(file);
 previewImage.src=url;
 previewImage.classList.remove('hidden');
 emptyState.classList.add('hidden');
 document.getElementById('removeImage').classList.remove('hidden');
 detectBtn.disabled=false;
 inputMessage.textContent='Image ready. Press Detect waste to ask the AI model.';
 cameraBox.classList.add('hidden');
 dropzone.classList.remove('hidden');
}

browseBtn.addEventListener('click',()=>fileInput.click());

document.getElementById('uploadTab').addEventListener('click',()=>{
 stopCamera();
 document.getElementById('uploadTab').classList.add('active');
 document.getElementById('cameraTab').classList.remove('active');
 dropzone.classList.remove('hidden');
 cameraBox.classList.add('hidden');
});

fileInput.addEventListener('change',e=>showFile(e.target.files[0]));

dropzone.addEventListener('dragover',e=>{
 e.preventDefault();
 dropzone.classList.add('dragging');
});

dropzone.addEventListener('dragleave',()=>{
 dropzone.classList.remove('dragging');
});

dropzone.addEventListener('drop',e=>{
 e.preventDefault();
 dropzone.classList.remove('dragging');
 showFile(e.dataTransfer.files[0]);
});

document.getElementById('removeImage').addEventListener('click',clearImage);

function clearImage(){
 selectedFile=null;
 previewImage.src='';
 previewImage.classList.add('hidden');
 emptyState.classList.remove('hidden');
 document.getElementById('removeImage').classList.add('hidden');
 detectBtn.disabled=true;
 fileInput.value='';
}

async function startCamera(){
 try{
  stopCamera();
  cameraStream=await navigator.mediaDevices.getUserMedia({
   video:{facingMode:{ideal:'environment'}},
   audio:false
  });
  cameraVideo.srcObject=cameraStream;
  cameraBox.classList.remove('hidden');
  dropzone.classList.add('hidden');
  document.getElementById('cameraTab').classList.add('active');
  document.getElementById('uploadTab').classList.remove('active');
  inputMessage.textContent='Camera is active. Capture a photo to detect.';
 }
 catch(err){
  inputMessage.textContent='Camera access failed. Allow permission and use HTTPS/localhost, or upload an image.';
 }
}

function stopCamera(){
 if(cameraStream){
  cameraStream.getTracks().forEach(t=>t.stop());
  cameraStream=null;
 }
 cameraVideo.srcObject=null;
}

document.getElementById('cameraTab').addEventListener('click',startCamera);

document.getElementById('stopCameraBtn').addEventListener('click',()=>{
 stopCamera();
 cameraBox.classList.add('hidden');
 dropzone.classList.remove('hidden');
});

document.getElementById('captureBtn').addEventListener('click',()=>{
 if(!cameraVideo.videoWidth)return;
 const canvas=document.createElement('canvas');
 canvas.width=cameraVideo.videoWidth;
 canvas.height=cameraVideo.videoHeight;
 canvas.getContext('2d').drawImage(cameraVideo,0,0);
 canvas.toBlob(blob=>{
  showFile(new File([blob],'camera-capture.jpg',{type:'image/jpeg'}));
  stopCamera();
 },'image/jpeg',.92);
});
detectBtn.addEventListener('click',async()=>{
 if(!selectedFile)return;

 detectBtn.disabled=true;
 inputMessage.textContent='Sending image to AI model... Please wait.';

 try{
  const formData=new FormData();
  formData.append('file',selectedFile);

  const response=await fetch(AI_API_URL,{
   method:'POST',
   body:formData
  });

  let data;

  try{
   data=await response.json();
  }
  catch(e){
   throw new Error('Backend returned an unreadable response.');
  }

  if(!response.ok){
   throw new Error(data.detail||data.message||'AI API error ('+response.status+').');
  }

  if(data.success===false){
   throw new Error(data.message||'AI prediction failed.');
  }

  const label=data.label||'unknown';
  const stream=getWasteStream(label,data.waste_stream||'');
  const binInfo=makeBinInfo(stream);

  currentResult={
   name:data.display_name||label.replaceAll('_',' ').replace(/\b\w/g,c=>c.toUpperCase()),
   group:label.split('_')[0].replace(/\b\w/g,c=>c.toUpperCase()),
   stream,
   bin:binInfo.bin,
   advice:binInfo.advice,
   note:binInfo.note,
   desc:binInfo.desc+' '+(data.note||''),
   confidence:Number(data.confidence)||0
  };

  document.getElementById('resultEmpty').classList.add('hidden');
  document.getElementById('resultContent').classList.remove('hidden');
  document.getElementById('wrongBin').classList.remove('hidden');

  document.getElementById('wasteName').textContent=currentResult.name;
  document.getElementById('confidence').textContent='AI Confidence · '+currentResult.confidence.toFixed(1)+'%';
  document.getElementById('resultDescription').textContent=currentResult.desc;
  document.getElementById('binName').textContent=currentResult.bin;
  document.getElementById('binAdvice').textContent=currentResult.advice;
  document.getElementById('materialGroup').textContent=currentResult.group;
  document.getElementById('sortingNote').textContent=currentResult.note;

  document.getElementById('binCard').style.background=
   currentResult.stream==='GREEN'?'#eaf8ef':'#eaf2ff';

  document.getElementById('binName').style.color=
   currentResult.stream==='GREEN'?'#20804b':'#1f57ba';

  document.getElementById('binFeedback').textContent='Select a bin to check.';

  inputMessage.textContent='AI prediction complete. Confidence is an estimate, not a guarantee.';
 }
 catch(err){
  inputMessage.textContent='AI request failed: '+err.message+' Make sure the FastAPI backend is running and the API URL is correct.';
  console.error(err);
 }
 finally{
  detectBtn.disabled=!selectedFile;
 }
});

function beep(){
 try{
  const AudioContext=window.AudioContext||window.webkitAudioContext;
  if(!AudioContext)return;

  const ctx=new AudioContext();
  const osc=ctx.createOscillator();
  const gain=ctx.createGain();

  osc.type='sine';
  osc.frequency.value=880;

  gain.gain.setValueAtTime(.001,ctx.currentTime);
  gain.gain.exponentialRampToValueAtTime(.18,ctx.currentTime+.02);
  gain.gain.exponentialRampToValueAtTime(.001,ctx.currentTime+.22);

  osc.connect(gain);
  gain.connect(ctx.destination);

  osc.start();
  osc.stop(ctx.currentTime+.23);
 }
 catch(e){
  console.log('Audio unavailable',e);
 }
}

document.querySelectorAll('.bin-choices button').forEach(btn=>
 btn.addEventListener('click',()=>{
  if(!currentResult){
   document.getElementById('binFeedback').textContent='Detect an image first.';
   return;
  }

  const chosen=btn.dataset.bin;
  const expected=currentResult.stream;

  if(expected==='UNKNOWN'){
   document.getElementById('binFeedback').textContent='⚠️ This item needs review. No correct bin is confirmed.';
   beep();
   return;
  }

  if(chosen===expected){
   document.getElementById('binFeedback').textContent='✅ Correct bin choice. No beep.';
  }
  else{
   document.getElementById('binFeedback').textContent='🔔 Wrong bin! Please choose '+currentResult.bin+'.';
   beep();
  }
 })
);

document.getElementById('soundTest').addEventListener('click',beep);

document.getElementById('resetBtn').addEventListener('click',()=>{
 stopCamera();
 clearImage();

 document.getElementById('resultEmpty').classList.remove('hidden');
 document.getElementById('resultContent').classList.add('hidden');
 document.getElementById('wrongBin').classList.add('hidden');

 currentResult=null;
 inputMessage.textContent='Select an image to begin. Real AI prediction is connected.';
});