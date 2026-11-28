function path = exportHTMLReport(project,comparison,outputFolder)
%EXPORTHTMLREPORT Write a self-contained printable engineering summary.
if ~isfolder(outputFolder), mkdir(outputFolder); end
path = fullfile(outputFolder,'HTR_report.html');
[fileID,message] = fopen(path,'w','n','UTF-8');
if fileID < 0
    error('HTRBench:InvalidPath','Cannot write HTML report: %s',message);
end
cleanup = onCleanup(@()fclose(fileID));
items = project.selectedItems();
fprintf(fileID,'%s\n','<!doctype html><html lang="zh"><head><meta charset="utf-8">');
fprintf(fileID,'%s\n','<meta name="viewport" content="width=device-width,initial-scale=1">');
fprintf(fileID,'%s\n','<title>HTRBench engineering report</title>');
fprintf(fileID,'%s\n',['<style>body{font-family:Arial,"Noto Sans CJK SC",sans-serif;', ...
    'color:#17283b;background:#f3f6f9;margin:0}main{max-width:1120px;', ...
    'margin:auto;padding:36px}header{background:#10253d;color:white;', ...
    'padding:26px 32px;border-radius:12px}h1{margin:0 0 8px;font-size:28px}', ...
    'h2{font-size:19px;margin:32px 0 12px}.muted{color:#577086}', ...
    '.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));', ...
    'gap:12px}.card,section{background:white;border:1px solid #d6e2ea;', ...
    'border-radius:10px;padding:16px;margin-top:12px}.card strong{font-size:21px}', ...
    '.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;', ...
    'font-size:13px}th,td{border-bottom:1px solid #dce5ec;padding:8px;', ...
    'text-align:right;white-space:nowrap}th:first-child,td:first-child{text-align:left}', ...
    'th{background:#eaf1f6}.note{border-left:4px solid #138c83;padding:10px 14px;', ...
    'background:#edf8f5}svg{width:100%;height:auto;border:1px solid #d6e2ea;', ...
    'background:white}@media print{body{background:white}main{padding:0}', ...
    'header{break-after:avoid}section{break-inside:avoid}}</style></head><body><main>']);
fprintf(fileID,'<header><h1>HTRBench 工程分析报告</h1><div>%s</div>', ...
    htmlEscape(project.name));
fprintf(fileID,'<div>比较模式：%s　|　铜板 ROI：%s</div></header>\n', ...
    htmlEscape(project.normalizationMode),htmlEscape(project.roi.name));
fprintf(fileID,'%s\n',['<p class="note"><b>口径说明</b>：P_ROI 为铜板投影内线路自产电功率；', ...
    'P_diffused 为载体掩膜内扩散代理量；Q_Cu 仅在有铜板温度和热参数时由实测反演。', ...
    '三者不能互换。缺失值显示为“未测量”。</p>']);
fprintf(fileID,'<h2>关键结果</h2><div class="cards">\n');
for k = 1:height(comparison.summary)
    row = comparison.summary(k,:);
    fprintf(fileID,'<div class="card"><div class="muted">%s</div>', ...
        htmlEscape(row.HTR));
    fprintf(fileID,'<strong>P_ROI %.2f W</strong><div>P_diffused %.2f W</div>', ...
        row.P_ROI_W,row.P_diffused_W);
    if isfinite(row.Q_Cu_W)
        fprintf(fileID,'<div>Q_Cu %.2f W</div></div>\n',row.Q_Cu_W);
    else
        fprintf(fileID,'<div>Q_Cu 未测量</div></div>\n');
    end
end
fprintf(fileID,'</div><h2>几何与标定依据</h2><section>\n');
fprintf(fileID,'<p>ROI 形状 %s；中心 (%.2f, %.2f) mm；尺寸 %.2f × %.2f mm；角度 %.2f°。</p>\n', ...
    htmlEscape(project.roi.shape),project.roi.centerMM, ...
    project.roi.sizeMM,project.roi.angleDeg);
fprintf(fileID,'%s\n','<div class="scroll"><table><thead><tr><th>HTR</th><th>标定方式</th><th>载体外接宽 (mm)</th><th>高 (mm)</th><th>参考误差 (%)</th><th>发热线长 (mm)</th><th>端点</th><th>分叉</th></tr></thead><tbody>');
for k = 1:numel(items)
    item = items(k);
    fprintf(fileID,'<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%.1f</td><td>%d</td><td>%d</td></tr>\n', ...
        htmlEscape(item.name),htmlEscape(item.calibration.method), ...
        numberText(item.carrierSizeMM(1),'%.1f'), ...
        numberText(item.carrierSizeMM(2),'%.1f'), ...
        numberText(item.calibration.scaleMismatchPct,'%.2f'), ...
        item.wireGraph.totalHeatingLengthMM(), ...
        item.wireGraph.endpointCount,item.wireGraph.branchpointCount);
end
fprintf(fileID,'%s\n','</tbody></table></div></section>');
writeCurve(fileID,comparison,items);
writeOverlay(fileID,project,items);
fprintf(fileID,'<h2>完整数值表</h2><section class="scroll"><table><thead><tr>');
names = comparison.summary.Properties.VariableNames;
for k = 1:numel(names)
    fprintf(fileID,'<th>%s</th>',htmlEscape(names{k}));
end
fprintf(fileID,'</tr></thead><tbody>\n');
for row = 1:height(comparison.summary)
    fprintf(fileID,'<tr>');
    for column = 1:numel(names)
        value = comparison.summary.(names{column})(row);
        if isnumeric(value)
            displayed = numberText(value,'%.5g');
        else
            displayed = htmlEscape(value);
        end
        fprintf(fileID,'<td>%s</td>',displayed);
    end
    fprintf(fileID,'</tr>\n');
end
fprintf(fileID,'%s\n','</tbody></table></section>');
fprintf(fileID,'%s\n',['<p class="muted">数据依据：当前工程的标定、走线图链、电阻温度参数、', ...
    '铜板 ROI 与可选 logger 记录。高斯扩散场是守恒代理模型，不是实测温度场。', ...
    '本文件含全部样式与矢量图，可直接打印为 PDF。</p></main></body></html>']);
end

function writeCurve(fileID,comparison,items)
values = comparison.P_ROI_T_W;
temperatures = comparison.T_C(:);
maximum = max(values(:));
if maximum <= 0, maximum = 1; end
minimumT = min(temperatures);
spanT = max(max(temperatures)-minimumT,eps);
fprintf(fileID,'%s\n','<h2>局部自产功率随温度变化</h2><section><svg viewBox="0 0 960 320" role="img" aria-label="P_ROI 对温度曲线">');
fprintf(fileID,'%s\n','<line x1="55" y1="275" x2="920" y2="275" stroke="#60758b"/><line x1="55" y1="65" x2="55" y2="275" stroke="#60758b"/>');
for k = 1:numel(items)
    color = colorHex(items(k).colorRGB);
    xValues = 55+865*(temperatures-minimumT)/spanT;
    yValues = 265-190*values(:,k)/maximum;
    points = strings(numel(xValues),1);
    for j = 1:numel(xValues)
        points(j) = sprintf('%.1f,%.1f',xValues(j),yValues(j));
    end
    fprintf(fileID,'<polyline fill="none" stroke="%s" stroke-width="3" points="%s"/>\n', ...
        color,join(points," "));
    fprintf(fileID,'<text x="700" y="%d" fill="%s" font-size="15">%s</text>\n', ...
        35+20*(k-1),color,htmlEscape(items(k).name));
end
fprintf(fileID,'<text x="850" y="305" font-size="13">T (°C)</text><text x="70" y="25" font-size="13">P_ROI (W)</text></svg></section>\n');
end

function writeOverlay(fileID,project,items)
allPoints = zeros(0,2);
for k = 1:numel(items)
    for edgeIndex = 1:numel(items(k).wireGraph.edges)
        allPoints = [allPoints;items(k).wireGraph.edges(edgeIndex).ptsMM]; %#ok<AGROW>
    end
end
if isempty(allPoints), return; end
minimum = min(allPoints,[],1);
maximum = max(allPoints,[],1);
span = max(maximum-minimum,1);
scale = min(840/span(1),420/span(2));
projectPoint = @(point) [60+(point(1)-minimum(1))*scale, ...
    480-(point(2)-minimum(2))*scale];
fprintf(fileID,'%s\n','<h2>物理基准走线叠加</h2><section><svg viewBox="0 0 960 540" role="img" aria-label="HTR 走线物理叠加">');
for k = 1:numel(items)
    color = colorHex(items(k).colorRGB);
    for edgeIndex = 1:numel(items(k).wireGraph.edges)
        edge = items(k).wireGraph.edges(edgeIndex);
        if ~edge.isHeating, continue; end
        points = strings(size(edge.ptsMM,1),1);
        for j = 1:size(edge.ptsMM,1)
            position = projectPoint(edge.ptsMM(j,:));
            points(j) = sprintf('%.1f,%.1f',position);
        end
        fprintf(fileID,'<polyline fill="none" stroke="%s" stroke-width="2.5" points="%s"/>\n', ...
            color,join(points," "));
    end
end
roi = project.roi;
switch string(roi.shape)
    case "rect"
        half = roi.sizeMM/2;
        local = [-half(1),-half(2);half(1),-half(2); ...
            half(1),half(2);-half(1),half(2);-half(1),-half(2)];
        rotation = [cosd(roi.angleDeg),-sind(roi.angleDeg); ...
            sind(roi.angleDeg),cosd(roi.angleDeg)];
        outline = local*rotation'+roi.centerMM;
    case "circle"
        angles = linspace(0,2*pi,101)';
        outline = roi.centerMM+roi.sizeMM(1)/2*[cos(angles),sin(angles)];
    otherwise
        vertices = roi.worldVertices();
        outline = [vertices;vertices(1,:)];
end
points = strings(size(outline,1),1);
for j = 1:size(outline,1)
    position = projectPoint(outline(j,:));
    points(j) = sprintf('%.1f,%.1f',position);
end
fprintf(fileID,'<polyline fill="none" stroke="#e28b15" stroke-width="3" stroke-dasharray="8,5" points="%s"/>\n', ...
    join(points," "));
fprintf(fileID,'%s\n','</svg></section>');
end

function value = colorHex(rgb)
components = round(255*max(0,min(1,rgb)));
value = sprintf('#%02X%02X%02X',components);
end

function value = numberText(number,format)
if isfinite(number)
    value = sprintf(format,number);
else
    value = '未测量';
end
end

function value = htmlEscape(raw)
value = char(string(raw));
value = strrep(value,'&','&amp;');
value = strrep(value,'<','&lt;');
value = strrep(value,'>','&gt;');
value = strrep(value,'"','&quot;');
value = strrep(value,'''','&#39;');
end
