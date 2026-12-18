/* AllInOne 단계 색 (version 2)
   ECU ALM · WebDesktop · AllInOneDesign · AllInOneCode 가 같은 ASPICE 단계에 같은 색을 쓰도록 한 곳에서 정함.
   원본은 webdesktop/shared/aio-stages.js 하나. 색을 바꿀 때는 원본을 고치고 version 을 올린 뒤
   ecualm/web/js/00-aio-stages.js · pcb-viewer/src/app/aio-stages.js · allinonecode/web/aio-stages.js 에 그대로 복사.
   색 띠와 제목 표시줄은 흰 글자를 올리므로 밝은 화면 · 어두운 화면 모두 같은 색을 씀
   (어두운 화면에서 글자색으로 쓸 때는 각 툴이 흰색을 섞어 밝게 함).
   version 2: 원색을 줄인 차분한 색. 채도를 절반쯤으로 낮추고, 가장 비슷한 두 단계의 색 차이는 version 1 보다 크게 함.
   AIO_STAGES.tools: 단계가 없는 화면(홈 · 뷰어)에서 그 툴 창에 쓰는 색. */
(function(g){
  var colors={
    SYS1:'#71426D', SYS2:'#456195', SYS3:'#005E71', SYS4:'#4D437A', SYS5:'#535D6B', VAL1:'#075A46',
    HWE1:'#864440', HWE2:'#713919', HWE3:'#795C27', HWE4:'#A56171',
    SWE1:'#3C6A3E', SWE2:'#2F7571', SWE3:'#6B7840', SWE4:'#8D4F6C', SWE5:'#534A40', SWE6:'#785E95',
    SUP:'#437A9D', MAN:'#9A6A3F'};
  var tools={alm:'#3E6596', aod:'#713919', aic:'#6B7840'};
  var AIO_STAGES=Object.freeze({
    version:2,
    colors:Object.freeze(colors),
    tools:Object.freeze(tools),
    color:function(key){ return Object.prototype.hasOwnProperty.call(colors,key)?colors[key]:''; }
  });
  g.AIO_STAGES=AIO_STAGES;
  if(typeof module!=='undefined')module.exports=AIO_STAGES;
})(typeof globalThis!=='undefined'?globalThis:this);
