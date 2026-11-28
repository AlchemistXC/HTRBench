function paths = exportComparisonReport(project, comparison, outputFolder)
%EXPORTCOMPARISONREPORT Write a source-backed CSV and raster PNG charts.
outputFolder = char(string(outputFolder));
if ~isfolder(outputFolder), mkdir(outputFolder); end
csvPath = fullfile(outputFolder,'HTR_comparison.csv');
curvePath = fullfile(outputFolder,'P_ROI_vs_T.png');
overlayPath = fullfile(outputFolder,'HTR_overlay.png');
writetable(comparison.summary,csvPath);
chart = uint8(255*ones(900,1600,3));
chart = drawSegment(chart,[100,800],[1500,800],[50,50,50],2);
chart = drawSegment(chart,[100,800],[100,80],[50,50,50],2);
for gridIndex = 1:4
    y = round(800-gridIndex*140);
    chart = drawSegment(chart,[100,y],[1500,y],[220,220,220],1);
end
curves = comparison.P_ROI_T_W;
yMax = max(curves(:));
if yMax <= 0, yMax = 1; end
palette = uint8(255*[0.05,0.43,0.82;0.88,0.28,0.16; ...
    0.18,0.62,0.32;0.55,0.27,0.70]);
for k = 1:size(curves,2)
    color = palette(mod(k-1,size(palette,1))+1,:);
    x = 100+1400*(comparison.T_C-min(comparison.T_C))/ ...
        max(eps,max(comparison.T_C)-min(comparison.T_C));
    y = 800-700*curves(:,k)/yMax;
    for segment = 1:numel(x)-1
        chart = drawSegment(chart,[x(segment),y(segment)], ...
            [x(segment+1),y(segment+1)],color,3);
    end
end
imwrite(chart,curvePath);
overlay = uint8(242*ones(1200,1200,3));
items = project.selectedItems();
for k = 1:numel(items)
    item = items(k);
    color = uint8(255*item.colorRGB);
    for edgeIndex = 1:numel(item.wireGraph.edges)
        edge = item.wireGraph.edges(edgeIndex);
        if ~edge.isHeating, continue; end
        points = edge.ptsMM;
        x = 600+4*points(:,1);
        y = 600-4*points(:,2);
        for segment = 1:numel(x)-1
            overlay = drawSegment(overlay,[x(segment),y(segment)], ...
                [x(segment+1),y(segment+1)],color,3);
        end
    end
end
roi = project.roi;
if string(roi.shape) == "rect"
    w = roi.sizeMM(1)/2; h = roi.sizeMM(2)/2;
    corners = [-w,-h;w,-h;w,h;-w,h;-w,-h];
elseif string(roi.shape) == "circle"
    theta = linspace(0,2*pi,181)';
    corners = roi.sizeMM(1)/2*[cos(theta),sin(theta)];
else
    vertices = roi.worldVertices();
    corners = [vertices-roi.centerMM;vertices(1,:)-roi.centerMM];
end
if string(roi.shape) == "poly"
    rotated = corners;
else
    rotated = [cosd(roi.angleDeg)*corners(:,1)-sind(roi.angleDeg)*corners(:,2), ...
        sind(roi.angleDeg)*corners(:,1)+cosd(roi.angleDeg)*corners(:,2)];
end
rotated = rotated+roi.centerMM;
for segment = 1:size(rotated,1)-1
    overlay = drawSegment(overlay,600+[4,-4].*rotated(segment,:), ...
        600+[4,-4].*rotated(segment+1,:),[20,20,20],3);
end
imwrite(overlay,overlayPath);
htmlPath = io.exportHTMLReport(project,comparison,outputFolder);
paths = struct('csv',csvPath,'curvePNG',curvePath, ...
    'overlayPNG',overlayPath,'html',htmlPath);
end

function canvas = drawSegment(canvas,first,last,color,thickness)
distance = norm(last-first);
count = max(1,ceil(distance*2));
for fraction = linspace(0,1,count+1)
    point = round(first+fraction*(last-first));
    x0 = max(1,point(1)-floor(thickness/2));
    x1 = min(size(canvas,2),point(1)+floor(thickness/2));
    y0 = max(1,point(2)-floor(thickness/2));
    y1 = min(size(canvas,1),point(2)+floor(thickness/2));
    if x0 > x1 || y0 > y1, continue; end
    for channel = 1:3
        canvas(y0:y1,x0:x1,channel) = color(channel);
    end
end
end
