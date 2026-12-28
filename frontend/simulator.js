/* BRAZIL ENERGY INTELLIGENCE | educational average-day energy accounting.
 * Not an electrical dispatch, capacity, reliability, deficit or causal model.
 * All energy inputs are MWh/day, sliders are percentages, not fractions.
 */
(function(root){
  "use strict";
  function simulateEnergy(inputs){
    const keys=["load_mwh","hydro_mwh","thermal_mwh","wind_mwh","solar_mwh","demandChangePct","thermalReplacementPct","windSharePct"];
    if(!inputs || keys.some(k=>typeof inputs[k]!=="number" || !Number.isFinite(inputs[k]))) throw new RangeError("Use números finitos");
    const [load,h,t,w,s,dc,tr,ws]=keys.map(k=>inputs[k]);
    if(Math.min(load,h,t,w,s)<0)throw new RangeError("Energia deve ser não negativa");
    if(dc< -20||dc>20||tr<0||tr>100||ws<0||ws>100)throw new RangeError("Parâmetro fora do intervalo");
    function account(load,h,t,w,s){
      const g=h+t+w+s;
      return {load_mwh:load,hydro_mwh:h,thermal_mwh:t,wind_mwh:w,solar_mwh:s,generation_mwh:g,balance_mwh:g-load,renewable_pct:g?100*(h+w+s)/g:null};
    }
    const replaced=t*tr/100;
    return {baseline:account(load,h,t,w,s),scenario:account(load*(1+dc/100),h,t-replaced,w+replaced*ws/100,s+replaced*(1-ws/100)),replaced_thermal_mwh:replaced};
  }
  root.simulateEnergy=simulateEnergy;
  if(typeof module!=="undefined"&&module.exports)module.exports={simulateEnergy};
})(typeof window!=="undefined"?window:globalThis);
