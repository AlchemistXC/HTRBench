function drawDatumAxes(axisHandle, calibration)
%DRAWDATUMAXES Overlay positive physical X and Y on rectified pixel axes.
origin = vision.physicalMMToPx([0,0],calibration);
xTip = vision.physicalMMToPx([30,0],calibration);
yTip = vision.physicalMMToPx([0,30],calibration);
first = plot(axisHandle,[origin(1),xTip(1)],[origin(2),xTip(2)], ...
    'Color',[1,0.7,0.1],'LineWidth',2);
second = plot(axisHandle,[origin(1),yTip(1)],[origin(2),yTip(2)], ...
    'Color',[0.2,0.8,1],'LineWidth',2);
first.HitTest = 'off';
second.HitTest = 'off';
end
