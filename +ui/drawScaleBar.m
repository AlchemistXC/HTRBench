function drawScaleBar(axisHandle,calibration)
%DRAWSCALEBAR Overlay a rounded physical-length reference on image axes.
if ~calibration.isCalibrated, return; end
xLimits = axisHandle.XLim;
yLimits = axisHandle.YLim;
widthPx = abs(diff(xLimits));
heightPx = abs(diff(yLimits));
if widthPx <= 0 || heightPx <= 0, return; end
targetMM = 0.18*widthPx/calibration.pxPerMm;
baseMM = 10^floor(log10(max(targetMM,eps)));
choicesMM = [1,2,5,10]*baseMM;
index = find(choicesMM <= targetMM,1,'last');
if isempty(index), index = 1; end
barMM = choicesMM(index);
barPx = barMM*calibration.pxPerMm;
xEnd = max(xLimits)-0.045*widthPx;
xStart = xEnd-barPx;
if strcmp(axisHandle.YDir,'reverse')
    yBar = max(yLimits)-0.065*heightPx;
    yText = yBar-0.025*heightPx;
else
    yBar = min(yLimits)+0.065*heightPx;
    yText = yBar+0.025*heightPx;
end
plot(axisHandle,[xStart,xEnd],[yBar,yBar], ...
    'Color',[0.05,0.08,0.12],'LineWidth',6,'HitTest','off');
plot(axisHandle,[xStart,xEnd],[yBar,yBar], ...
    'Color',[1,1,1],'LineWidth',3,'HitTest','off');
text(axisHandle,(xStart+xEnd)/2,yText,sprintf('%g mm',barMM), ...
    'Color',[1,1,1],'BackgroundColor',[0.05,0.08,0.12], ...
    'FontWeight','bold','HorizontalAlignment','center', ...
    'FontSize',10,'HitTest','off');
end
