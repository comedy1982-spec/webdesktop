/* AllInOne 단계 색 (version 2)
   ECU ALM · WebDesktop · AllInOneDesign · AllInOneCode 가 같은 ASPICE 단계에 같은 색을 쓰도록 한 곳에서 정함.
   원본은 webdesktop/shared/aio-stages.js 하나. 색을 바꿀 때는 원본을 고치고 version 을 올린 뒤
   ecualm/web/js/00-aio-stages.js · pcb-viewer/src/app/aio-stages.js · allinonecode/web/aio-stages.js 에 그대로 복사.
   색 띠와 제목 표시줄은 흰 글자를 올리므로 밝은 화면 · 어두운 화면 모두 같은 색을 씀
   (어두운 화면에서 글자색으로 쓸 때는 각 툴이 흰색을 섞어 밝게 함).
   version 2: 원색을 줄인 차분한 색. 채도를 version 1 의 약 1/4 로 낮추고(회색에 가까운 톤), 단계 계열은 유지.
   밝기 차이로 단계를 구분하며 가장 비슷한 두 단계의 색 차이는 version 1 이상.
   AIO_STAGES.tools: 단계가 없는 화면(홈 · 뷰어)에서 그 툴 창에 쓰는 색. */
(function(g){
  var colors={
    SYS1:'#866D83', SYS2:'#65748E', SYS3:'#496972', SYS4:'#514D69', SYS5:'#555A60', VAL1:'#345247',
    HWE1:'#82605C', HWE2:'#6D5041', HWE3:'#6F6049', HWE4:'#65454C',
    SWE1:'#4C614C', SWE2:'#587674', SWE3:'#6A7156', SWE4:'#745562', SWE5:'#79746F', SWE6:'#6E627E',
    SUP:'#364E5E', MAN:'#5B4532'};
  var tools={alm:'#52657D', aod:'#6D5041', aic:'#6A7156'};
  var AIO_STAGES=Object.freeze({
    version:2,
    colors:Object.freeze(colors),
    tools:Object.freeze(tools),
    color:function(key){ return Object.prototype.hasOwnProperty.call(colors,key)?colors[key]:''; }
  });
  g.AIO_STAGES=AIO_STAGES;
  if(typeof module!=='undefined')module.exports=AIO_STAGES;
})(typeof globalThis!=='undefined'?globalThis:this);
