// OpenPeriferic • AGPL-3.0 • API de OpenMouse src/device/controller.ts
import {createInterface} from "node:readline";
import {createSupportedClient, clientSupportScore, deviceBrand} from "@openmouse/protocol/drivers/registry";

const out = obj => process.stdout.write(JSON.stringify(obj)+"\n");
console.log = console.error;
const lines = createInterface({input:process.stdin});
const devices = [];
let pending;
class Hid extends EventTarget {
  constructor(info) {
    super();
    Object.assign(this,info);
    this.opened=false;
  }
  async open(){ this.opened=true; }
  async close(){ this.opened=false; }
  sendFeatureReport(reportId,data){
    if (!this.opened || reportId!==8 || pending) throw Error("Canal HID inválido.");
    const bytes = ArrayBuffer.isView(data)
      ? new Uint8Array(data.buffer,data.byteOffset,data.byteLength) : new Uint8Array(data);
    return new Promise(resolve=>{
      pending=resolve;
      out({send:[reportId,...bytes]});
    });
  }
}
globalThis.window=globalThis;
globalThis.HIDDevice=Hid;
Object.defineProperty(navigator,"hid",{value:Object.assign(new EventTarget(),{
  getDevices:async()=>devices
})});

let client, cache, principal;
// O registro reconhece mais dispositivos do que os transportes locais atendem.
// Recebemos só as coleções de uma rota física, já agrupadas pelo backend.
function select(group) {
  const first=group[0];
  if (!first || group.some(d=>d.vendorId!==first.vendorId || d.productId!==first.productId)) return null;
  const m719=first.vendorId===0x25a7 && [0xfa7e,0xfab0].includes(first.productId);
  const hero=first.vendorId===0x046d && first.productId===0xc08b &&
    group.every(d=>/\bG502\s+HERO\b/i.test(d.productName));
  if (!m719 && !hero) return null;
  const page=(d,p,u)=>d.collections.some(c=>c.usagePage===p && (u==null || c.usage===u));
  if (m719 && [0xff01,0xff02].some(p=>group.filter(d=>page(d,p)).length!==1)) return null;
  const candidates=group.filter(d=>m719 ? page(d,0xff02) || page(d,0xff01) : page(d,0xff00,2))
    .map(device=>({device,score:clientSupportScore(device)}))
    .filter(x=>x.score>0).sort((a,b)=>b.score-a.score);
  const best=candidates[0];
  if (!best || best.score===candidates[1]?.score) return null;
  const adapter=createSupportedClient(best.device);
  if (!adapter || deviceBrand(adapter)!==(m719 ? "Redragon" : "Logitech")) return null;
  return {adapter, route:m719 ? "m719" : "logitech_hidpp"};
}

async function run({interfaces,op,value,stage,keep}) {
  if(!client){
    devices.push(...interfaces.map(info=>new Hid(info)));
    const selected=select(devices);
    if(op==="select") return selected?.route ?? null;
    // HID++ usa o transporte nativo de relatórios longos em Python.
    if(selected?.route!=="m719") throw Error("Interfaces incompatíveis com o canal M719.");
    client=selected.adapter;
    await client.open();
    if(keep && client.startNotifications) await client.startNotifications(()=>out({changed:true}));
  }
  if(op==="online") return await client.checkOnline();
  if(op==="quick" && cache) {
    if(client.isWireless() && !(await client.checkOnline())) throw Error("Mouse sem fio inativo.");
    const battery=await client.readBattery();
    const index=await client.readActiveStageIndex();
    if(index<cache.stages.length && battery){
      Object.assign(cache,{index,dpi:cache.stages[index],battery:battery.percent,charging:battery.charging});
      return cache;
    }
    cache=null;
  }
  async function snapshot(){
    const s=await client.readStatus();
    if(s.ui?.settingsReady===false) throw Error("Mova o mouse e tente novamente.");
    const options=Array.from(await client.getDpiOptions() ?? []);
    const stages=s.dpiStages??[], index=s.activeDpiStage;
    const light=s.lighting??s.lightingZones?.[0];
    principal=light;
    const modes=light?.colorModes??[];
    const indicator=s.lightingZones?.find(x=>x.zone==="DPI indicator");
    const result={
      indicator:indicator ? {mode:indicator.mode,modes:indicator.modes??[]} : {},
      battery:s.batteryPercent,charging:s.batteryState==="Charging",
      firmware:s.firmwareVersion??null,
      lighting:client.setLighting && light ? {mode:light.mode, modes:light.modes??[],
        brightness:light.brightness, levels:light.brightnessLevels??[], colors:modes} : {},
      buttons:client.setButtonMapping ? s.buttonMappings??{} : {},
      actions:s.buttonOptions??[], fixed:s.fixedButtons??[],
      maxStages:client.setDpiStageCount && s.ui?.dpiStageEditor?.countEditable
        ? s.ui.dpiStageEditor.maxStages : 0,
      dpi:s.dpi, stages, index, options, rates:s.supportedPollingRates??[], hz:s.pollingRateHz,
      colors:s.dpiStageColors??[], color:light?.color,
      canDpi:!!(client.setDpiStageValue || client.setDpi),
      canStage:!!client.setActiveDpiStage, canRate:!!client.setPollingRate,
      canColor:!!client.setLighting && modes.length>0,
      canStageColor:!!client.setDpiStageColor
    };
    return result;
  }
  const result=cache && op!=="read" ? cache : await snapshot();
  cache=result;
  if(op==="read"||op==="quick") return result;
  const {stages,index,options}=result;
  const light=result.lighting,modes=light.colors??[];
    const valid=Number.isInteger(stage)&&stage>=0&&stage<stages.length;
    const hex=/^#[0-9a-f]{6}$/i.test(value);
    if(op==="count" && Number.isInteger(value) && value>=1 && value<=result.maxStages){
      await client.setDpiStageCount(value);
    } else if(op==="indicator" && result.indicator.modes?.includes(value)){
      await client.setLighting({zone:"DPI indicator",mode:value});
    } else if(op==="button"){
      const [button,action]=value;
      if(!Object.hasOwn(result.buttons,button) || result.fixed.includes(button) ||
         button==="Left (1)" || (result.buttons[button]==="Left click" &&
         !Object.entries(result.buttons).some(([k,v])=>k!==button && v==="Left click")) ||
         !result.actions.includes(action)) throw Error("Botão protegido ou ação incompatível.");
      await client.setButtonMapping(button,action);
    } else if(op==="lighting" && result.lighting.modes?.includes(value.mode)){
      const next={...principal, mode:value.mode};
      if(value.brightness!=null){
        if(!light.levels?.includes(value.brightness)) throw Error("Brilho incompatível.");
        next.brightness=value.brightness;
      }
      if(value.color!=null){
        if(!modes.includes(value.mode)||!/^#[0-9a-f]{6}$/i.test(value.color)) throw Error("Cor incompatível.");
        next.color=value.color;
      }
      await client.setLighting(next);
    } else if(op==="dpi" && options.includes(value) && (index===stage||client.setDpiStageValue) && valid){
      if(client.setDpiStageValue) await client.setDpiStageValue(stage,value);
      else await client.setDpi(value);
    } else if(op==="stage" && valid) await client.setActiveDpiStage(stage);
    else if(op==="rate" && result.rates.includes(value)) await client.setPollingRate(value);
    else if(op==="stageColor" && hex && valid && result.colors[stage])
      await client.setDpiStageColor(stage,value);
    else if(op==="color" && hex && result.canColor){
      const mode=modes.includes(light.mode)?light.mode:modes[0];
      await client.setLighting({...principal, mode, color:value});
    } else throw Error("Ajuste incompatível ou estágio alterado. Atualize o dispositivo.");
    if(!keep) return {sent:true};
    // These setters read back and validate their own EEPROM fields before resolving.
    if(op==="stage") Object.assign(result,{index:stage,dpi:stages[stage]});
    else if(op==="dpi"){
      result.stages[stage]=value;
      if(index===stage) result.dpi=value;
    } else if(op==="rate") result.hz=value;
    else cache=await snapshot();
    return cache;
}
lines.on("line",line=>{
  const msg=JSON.parse(line);
  if(msg.interfaces){
    run(msg).then(result=>out({result})).catch(e=>{cache=null;out({error:e.message})})
      .finally(()=>{if(!msg.keep) lines.close()});
  } else if(msg.ack){
    const resolve=pending; pending=null; resolve?.();
  } else if(msg.input){
    const [reportId,...bytes]=msg.input;
    const device=devices.find(d=>d.collections.some(c=>c.usagePage===0xff01));
    if(!device) return;
    const data=new DataView(Uint8Array.from(bytes).buffer);
    const event=Object.assign(new Event("inputreport"),{device,data,reportId});
    device.dispatchEvent(event);
    device.oninputreport?.(event);
  }
});
