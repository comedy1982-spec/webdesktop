/* AllInOne 단계 색 (version 1)
   ECU ALM · WebDesktop · AllInOneDesign · AllInOneCode 가 같은 ASPICE 단계에 같은 색을 쓰도록 한 곳에서 정함.
   원본은 webdesktop/shared/aio-stages.js 하나. 색을 바꿀 때는 원본을 고치고 version 을 올린 뒤
   ecualm/web/js/00-aio-stages.js · pcb-viewer/src/app/aio-stages.js · allinonecode/web/aio-stages.js 에 그대로 복사.
   색 띠와 제목 표시줄은 흰 글자를 올리므로 밝은 화면 · 어두운 화면 모두 같은 색을 씀
   (어두운 화면에서 글자색으로 쓸 때는 각 툴이 흰색을 섞어 밝게 함).
   AIO_STAGES.tools: 단계가 없는 화면(홈 · 뷰어)에서 그 툴 창에 쓰는 색. */
(function(g){
  var colors={
    SYS1:'#86198F', SYS2:'#1E40AF', SYS3:'#0E7490', SYS4:'#4338CA', SYS5:'#334155', VAL1:'#047857',
    HWE1:'#991B1B', HWE2:'#C2410C', HWE3:'#854D0E', HWE4:'#E11D48',
    SWE1:'#15803D', SWE2:'#115E59', SWE3:'#4D7C0F', SWE4:'#DB2777', SWE5:'#57534E', SWE6:'#7C3AED',
    SUP:'#0369A1', MAN:'#B45309'};
  var tools={alm:'#1F5FBF', aod:'#C2410C', aic:'#4D7C0F'};
  var AIO_STAGES=Object.freeze({
    version:1,
    colors:Object.freeze(colors),
    tools:Object.freeze(tools),
    color:function(key){ return Object.prototype.hasOwnProperty.call(colors,key)?colors[key]:''; }
  });
  g.AIO_STAGES=AIO_STAGES;
  if(typeof module!=='undefined')module.exports=AIO_STAGES;
})(typeof globalThis!=='undefined'?globalThis:this);
