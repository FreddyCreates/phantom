// Bounded local PCM microphone frame bridge. No retained or transmitted data.
class PhantomMicCapture extends AudioWorkletProcessor {
 constructor(){super();this.samples=new Float32Array(1024);this.count=0}
 process(inputs,outputs){
  const input=inputs[0]?.[0],output=outputs[0]?.[0];if(output)output.fill(0);
  if(!input?.length)return true;
  for(let i=0;i<input.length;i++){this.samples[this.count++]=input[i];if(this.count===this.samples.length){const frame=this.samples;this.samples=new Float32Array(1024);this.count=0;this.port.postMessage(frame,[frame.buffer])}}
  return true
 }
}
registerProcessor('phantom-mic-capture',PhantomMicCapture);
