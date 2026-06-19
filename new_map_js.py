NEW_MAP_JS = r"""// ─── MAPA ELEITORAL ───
let _leafMap=null,_geoLayer=null;
let _mapCargo='GOVERNADOR',_mapMode='winner';
let _muniDataCache={};
let _drillChart=null;
const MAP_PALETTE=['#4f6ef7','#f7934f','#4fcf8c','#f74f6e','#a855f7','#06b6d4','#fbbf24','#ec4899','#10b981','#fb923c','#818cf8','#34d399'];

function initMapSection(){
  var loadEl=document.getElementById('map-loading');
  if(loadEl)loadEl.remove();
  _leafMap=L.map('pimap',{zoomControl:false,attributionControl:true});
  L.control.zoom({position:'bottomright'}).addTo(_leafMap);
  L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png',{
    attribution:'&copy; <a href="https://www.openstreetmap.org/copyright" style="color:#8b93b8">OSM</a> &copy; <a href="https://carto.com/attributions" style="color:#8b93b8">CARTO</a>',
    subdomains:'abcd',maxZoom:19
  }).addTo(_leafMap);
  document.getElementById('map-cargo-tabs').addEventListener('click',function(e){
    var btn=e.target.closest('.map-tab');
    if(!btn)return;
    document.querySelectorAll('.map-tab').forEach(function(t){t.classList.remove('active');});
    btn.classList.add('active');
    _mapCargo=btn.dataset.cargo;
    updateMapCandSelect();
    renderMapLayer();
  });
  updateMapCandSelect();
  renderMapLayer();
}

function setMapMode(mode){
  _mapMode=mode;
  document.getElementById('mode-btn-winner').classList.toggle('active',mode==='winner');
  document.getElementById('mode-btn-candidate').classList.toggle('active',mode==='candidate');
  var wrap=document.getElementById('map-cand-wrap');
  var hl=document.getElementById('map-heat-legend');
  var il=document.getElementById('map-legend-items');
  if(mode==='candidate'){wrap.classList.remove('hidden');hl.style.display='flex';il.style.display='none';}
  else{wrap.classList.add('hidden');hl.style.display='none';il.style.display='flex';}
  renderMapLayer();
}

function updateMapCandSelect(){
  var sel=document.getElementById('map-cand-sel');
  sel.innerHTML=DATA.cargos[_mapCargo].ranking.map(function(x){
    return '<option value="'+x[0]+'">'+tc(x[0])+'</option>';
  }).join('');
}

function precomputeMapData(cargo){
  if(_muniDataCache[cargo])return _muniDataCache[cargo];
  var d=DATA.cargos[cargo];
  var res={};
  DATA.municipios.forEach(function(muni){
    var ranked=d.ranking.map(function(x){
      return {n:x[0],v:((d.by_municipio[x[0]]||{})[muni]||0)};
    }).filter(function(x){return x.v>0;}).sort(function(a,b){return b.v-a.v;});
    if(!ranked.length)return;
    var total=ranked.reduce(function(s,x){return s+x.v;},0);
    var margin=ranked[0].v-(ranked[1]?ranked[1].v:0);
    res[muni]={winner:ranked[0].n,winnerVotes:ranked[0].v,total:total,margin:margin,
      marginPct:total>0?margin/total:0,ranked:ranked.slice(0,8)};
  });
  _muniDataCache[cargo]=res;
  return res;
}

function buildWinnerColorMap(muniData){
  var wins={};
  Object.values(muniData).forEach(function(x){wins[x.winner]=(wins[x.winner]||0)+1;});
  var sorted=Object.entries(wins).sort(function(a,b){return b[1]-a[1];});
  var cm={};
  sorted.forEach(function(entry,i){cm[entry[0]]=i<MAP_PALETTE.length?MAP_PALETTE[i]:'#4b5563';});
  return {colorMap:cm,sorted:sorted};
}

function interpColor(t,dark,light){
  var r1=parseInt(dark.slice(1,3),16),g1=parseInt(dark.slice(3,5),16),b1=parseInt(dark.slice(5,7),16);
  var r2=parseInt(light.slice(1,3),16),g2=parseInt(light.slice(3,5),16),b2=parseInt(light.slice(5,7),16);
  return 'rgb('+Math.round(r1+(r2-r1)*t)+','+Math.round(g1+(g2-g1)*t)+','+Math.round(b1+(b2-b1)*t)+')';
}

function renderMapLayer(){
  if(!_leafMap)return;
  if(_geoLayer){_geoLayer.remove();_geoLayer=null;}
  var cargo=_mapCargo;
  var mode=_mapMode;
  var muniData=precomputeMapData(cargo);
  var wcm=buildWinnerColorMap(muniData);
  var colorMap=wcm.colorMap;
  var sorted=wcm.sorted;
  var selCand=document.getElementById('map-cand-sel').value||null;
  var candByMuni={};
  var candMaxVotes=1;
  if(mode==='candidate'&&selCand){
    candByMuni=DATA.cargos[cargo].by_municipio[selCand]||{};
    var vals=Object.values(candByMuni);
    candMaxVotes=vals.length?Math.max.apply(null,vals):1;
    document.getElementById('map-heat-bar').style.background='linear-gradient(to right,#1a2035,'+CARGO_COLORS[cargo]+')';
  }
  _geoLayer=L.geoJSON(PIMAP_GEO,{
    style:function(feature){
      var tse=feature.properties.tse;
      var md=tse?muniData[tse]:null;
      if(!md)return{fillColor:'#1e2235',fillOpacity:0.65,weight:0.5,color:'#0f1117'};
      if(mode==='winner'){
        return{fillColor:colorMap[md.winner]||'#4b5563',fillOpacity:0.45+md.marginPct*0.45,weight:0.5,color:'#0f1117'};
      }else{
        var v=candByMuni[tse]||0;
        return{fillColor:interpColor(Math.pow(v/candMaxVotes,0.5),'#1a2035',CARGO_COLORS[cargo]),fillOpacity:0.85,weight:0.5,color:'#0f1117'};
      }
    },
    onEachFeature:function(feature,layer){
      var tse=feature.properties.tse;
      var md=tse?muniData[tse]:null;
      if(!tse||!md)return;
      var tip='<div style="font-weight:700;font-size:13px;margin-bottom:4px">'+tc(tse)+'</div>';
      if(mode==='winner'){
        tip+='<div style="color:#8b93b8">&#127942; <strong style="color:#e8eaf6">'+tc(sh(md.winner,24))+'</strong></div>';
        tip+='<div style="color:#8b93b8;margin-top:2px">'+fmt(md.winnerVotes)+' votos &middot; margem '+(md.marginPct*100).toFixed(1)+'%</div>';
      }else if(selCand){
        tip+='<div style="color:#8b93b8">'+tc(sh(selCand,22))+': <strong style="color:#e8eaf6">'+fmt(candByMuni[tse]||0)+'</strong></div>';
      }
      tip+='<div style="color:#8b93b8;font-size:11px;margin-top:3px">Total: '+fmt(md.total)+' votos &middot; clique para detalhes</div>';
      layer.bindTooltip(tip,{sticky:true,className:'map-tooltip',opacity:1});
      layer.on({
        mouseover:function(e){
          e.target.setStyle({weight:2.5,color:'#ffffff',fillOpacity:Math.min((e.target.options.fillOpacity||0.7)+0.15,1)});
          e.target.bringToFront();
        },
        mouseout:function(e){if(_geoLayer)_geoLayer.resetStyle(e.target);},
        click:function(){
          showMapDrill(tse,_mapCargo,muniData[tse],colorMap,_mapMode,document.getElementById('map-cand-sel').value||null);
        }
      });
    }
  }).addTo(_leafMap);
  _leafMap.fitBounds(_geoLayer.getBounds(),{padding:[8,8]});
  document.getElementById('map-stat-coverage').textContent=Object.keys(muniData).length+' municípios';
  if(mode==='winner'&&sorted.length){
    document.getElementById('map-stat-winner').textContent='🏆 '+tc(sh(sorted[0][0],20))+' — '+sorted[0][1]+' cidades';
  }else if(selCand){
    var tot=Object.values(candByMuni).reduce(function(s,v){return s+v;},0);
    document.getElementById('map-stat-winner').textContent=tc(sh(selCand,22))+': '+fmt(tot)+' votos';
  }
  var el=document.getElementById('map-legend-items');
  var hl=document.getElementById('map-heat-legend');
  if(mode==='winner'){
    el.style.display='flex';hl.style.display='none';
    el.innerHTML=sorted.slice(0,8).map(function(entry){
      return '<div class="map-legend-item"><div class="map-leg-swatch" style="background:'+colorMap[entry[0]]+'"></div><span>'+tc(sh(entry[0],20))+' <span style="opacity:0.6">('+entry[1]+')</span></span></div>';
    }).join('')+(sorted.length>8?'<div class="map-legend-item"><div class="map-leg-swatch" style="background:#4b5563"></div><span style="opacity:0.6">Outros</span></div>':'');
  }else{el.style.display='none';hl.style.display='flex';}
}

function showMapDrill(muni,cargo,mdata,colorMap,mode,selCand){
  if(!mdata)return;
  document.getElementById('map-no-drill').classList.add('hidden');
  var content=document.getElementById('map-drill-content');
  content.classList.remove('hidden');
  if(_drillChart){_drillChart.destroy();_drillChart=null;}
  var t=DATA.totals[cargo];
  var stateTotal=t.validos+t.brancos+t.nulos;
  var stateLeadPct=DATA.cargos[cargo].ranking[0][1]/stateTotal;
  var localWinPct=mdata.winnerVotes/mdata.total;
  var winColor=colorMap[mdata.winner]||'#4f6ef7';
  var vsDelta=localWinPct-stateLeadPct;
  var vsColor=vsDelta>=0?'#4fcf8c':'#f74f6e';
  var vsArrow=vsDelta>=0?'&uarr;':'&darr;';
  var selVotes=selCand?((DATA.cargos[cargo].by_municipio[selCand]||{})[muni]||0):0;
  var selRank=selCand?(mdata.ranked.findIndex(function(x){return x.n===selCand;})+1):0;
  var selPct=mdata.total>0?(selVotes/mdata.total*100).toFixed(1):'0';
  var medals=['&#129351;','&#129352;','&#129353;'];
  var rankedHTML='';
  for(var i=0;i<mdata.ranked.length;i++){
    var rn=mdata.ranked[i].n,rv=mdata.ranked[i].v;
    var rPct=(rv/mdata.total*100).toFixed(1);
    var rBar=(rv/mdata.ranked[0].v*100).toFixed(0);
    var rCol=colorMap[rn]||'#4b5563';
    var rHL=rn===selCand;
    var medal=i<3?medals[i]:'<span style="color:var(--text-muted);font-size:0.74rem">'+(i+1)+'</span>';
    rankedHTML+='<div class="muni-bar-row"'+(rHL?' style="background:rgba(251,191,36,0.07);border-radius:6px;padding:7px 6px;margin:0 -6px"':'')+'>'+
      '<span style="width:20px;text-align:center;flex-shrink:0">'+medal+'</span>'+
      '<span style="flex:1;font-size:0.82rem;font-weight:'+(i===0||rHL?700:400)+';overflow:hidden;text-overflow:ellipsis;white-space:nowrap;margin:0 8px" title="'+tc(rn)+'">'+tc(sh(rn,22))+'</span>'+
      '<div style="width:70px;background:rgba(255,255,255,0.05);border-radius:3px;height:4px;flex-shrink:0"><div style="width:'+rBar+'%;height:4px;border-radius:3px;background:'+rCol+'"></div></div>'+
      '<span style="font-size:0.8rem;font-weight:700;width:58px;text-align:right;flex-shrink:0">'+fmt(rv)+'</span>'+
      '<span style="font-size:0.7rem;color:var(--text-muted);width:38px;text-align:right;flex-shrink:0">'+rPct+'%</span>'+
      '</div>';
  }
  var selCardHTML='';
  if(selCand&&selCand!==mdata.winner){
    selCardHTML='<div style="background:rgba(251,191,36,0.08);border:1px solid rgba(251,191,36,0.25);border-radius:10px;padding:12px;margin-bottom:14px">'+
      '<div style="font-size:0.68rem;font-weight:700;text-transform:uppercase;letter-spacing:0.5px;color:#fbbf24;margin-bottom:4px">&#128205; Candidato selecionado</div>'+
      '<div style="font-size:0.9rem;font-weight:600;color:#fff">'+tc(sh(selCand,30))+'</div>'+
      '<div style="display:flex;align-items:baseline;gap:8px;margin-top:4px">'+
        '<span style="font-size:1.3rem;font-weight:800;color:#fbbf24">'+fmt(selVotes)+'</span>'+
        '<span style="font-size:0.78rem;color:var(--text-muted)">'+(selRank>0?selRank+'&ordm; lugar &middot; ':'')+selPct+'%</span>'+
      '</div>'+
    '</div>';
  }
  content.innerHTML=
    '<div style="display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:14px">'+
      '<div><div style="font-size:1.1rem;font-weight:700;color:#fff">'+tc(muni)+'</div>'+
      '<div style="font-size:0.72rem;color:var(--text-muted);margin-top:3px">'+CARGO_ICONS[cargo]+' '+cargo.toLowerCase()+' &middot; '+fmt(mdata.total)+' votos</div></div>'+
      '<button class="map-drill-close" onclick="closeMapDrill()">&#x2715;</button>'+
    '</div>'+
    '<div style="background:'+winColor+'18;border:1px solid '+winColor+'40;border-radius:10px;padding:12px;margin-bottom:14px">'+
      '<div style="font-size:0.68rem;font-weight:700;text-transform:uppercase;letter-spacing:0.5px;color:'+winColor+';margin-bottom:4px">&#127942; Vencedor no município</div>'+
      '<div style="font-size:0.95rem;font-weight:700;color:#fff">'+tc(mdata.winner)+'</div>'+
      '<div style="display:flex;align-items:baseline;gap:8px;margin-top:4px">'+
        '<span style="font-size:1.4rem;font-weight:800;color:'+winColor+'">'+fmt(mdata.winnerVotes)+'</span>'+
        '<span style="font-size:0.78rem;color:var(--text-muted)">'+(localWinPct*100).toFixed(1)+'% &middot; margem +'+fmt(mdata.margin)+'</span>'+
      '</div>'+
    '</div>'+
    selCardHTML+
    '<div style="font-size:0.72rem;font-weight:600;text-transform:uppercase;letter-spacing:0.5px;color:var(--text-muted);margin-bottom:8px">Ranking local &mdash; Top '+mdata.ranked.length+'</div>'+
    '<div style="margin-bottom:14px">'+rankedHTML+'</div>'+
    '<div style="height:160px;margin-bottom:14px"><canvas id="drill-chart"></canvas></div>'+
    '<div style="background:var(--surface2);border-radius:10px;padding:12px">'+
      '<div style="font-size:0.72rem;font-weight:600;text-transform:uppercase;letter-spacing:0.5px;color:var(--text-muted);margin-bottom:10px">vs. M&eacute;dia Estadual</div>'+
      '<div style="display:flex;flex-direction:column;gap:8px;font-size:0.82rem">'+
        '<div style="display:flex;justify-content:space-between"><span style="color:var(--text-muted)">Total votos no munic.</span><span style="font-weight:700">'+fmt(mdata.total)+'</span></div>'+
        '<div style="display:flex;justify-content:space-between"><span style="color:var(--text-muted)">Vencedor local</span><span style="font-weight:700;color:'+vsColor+'">'+(localWinPct*100).toFixed(1)+'% '+vsArrow+' est. '+(stateLeadPct*100).toFixed(1)+'%</span></div>'+
        '<div style="display:flex;justify-content:space-between"><span style="color:var(--text-muted)">Candidatos com votos</span><span style="font-weight:700">'+mdata.ranked.length+'</span></div>'+
      '</div>'+
    '</div>';
  setTimeout(function(){
    var ctx=document.getElementById('drill-chart');
    if(!ctx)return;
    var top5=mdata.ranked.slice(0,5);
    _drillChart=new Chart(ctx.getContext('2d'),{
      type:'doughnut',
      data:{
        labels:top5.map(function(x){return tc(sh(x.n,18));}),
        datasets:[{data:top5.map(function(x){return x.v;}),
          backgroundColor:top5.map(function(x){return colorMap[x.n]||'#4b5563';}),
          borderWidth:2,borderColor:'#1a1d27',hoverOffset:6}]
      },
      options:{responsive:true,maintainAspectRatio:false,cutout:'55%',
        plugins:{
          legend:{position:'right',labels:{font:{size:10},padding:7,boxWidth:10}},
          tooltip:{callbacks:{label:function(c){return ' '+fmt(c.raw)+' ('+(c.raw/mdata.total*100).toFixed(1)+'%)' ;}}}
        }
      }
    });
  },40);
}

function closeMapDrill(){
  document.getElementById('map-no-drill').classList.remove('hidden');
  document.getElementById('map-drill-content').classList.add('hidden');
  if(_drillChart){_drillChart.destroy();_drillChart=null;}
}
"""

print('New map JS block size:', len(NEW_MAP_JS), 'chars')
print('OK')
