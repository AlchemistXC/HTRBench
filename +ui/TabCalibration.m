classdef TabCalibration < handle
    % Image loading, four-point rectification and datum selection.
    properties
        App
        Tab
        Axes
        WidthField
        HeightField
        ResolutionField
        OriginXField
        OriginYField
        AxisAngleField
        DisplayField
        Reference1Field
        Reference2Field
        CarrierLabel
        AutoScaleButton
        RectifyButton
        DatumButton
        PresentedItemID = ""
    end
    methods
        function view = TabCalibration(app,parent)
            view.App = app;
            view.Tab = uitab(parent,'Title','1  校正');
            layout = uigridlayout(view.Tab,[1,2]);
            layout.ColumnWidth = {'3x',360};
            view.Axes = uiaxes(layout);
            view.Axes.Layout.Column = 1;
            title(view.Axes,'写真と載体輪郭');
            controls = uigridlayout(layout,[19,2]);
            controls.Layout.Column = 2;
            controls.ColumnWidth = {150,'1x'};
            controls.RowSpacing = 2;
            controls.Padding = [4,4,4,4];
            controls.RowHeight = [repmat({28},1,5),repmat({32},1,8), ...
                {32,28,28,28,42,60}];
            view.WidthField = view.numeric(controls,1,'既知矩形の幅 (mm)',0);
            view.HeightField = view.numeric(controls,2,'既知矩形の高さ (mm)',0);
            view.ResolutionField = view.numeric(controls,3,'px/mm',4);
            view.Reference1Field = view.numeric(controls,4,'基準線 1 (mm)',0);
            view.Reference2Field = view.numeric(controls,5,'基準線 2 (mm)',0);
            view.WidthField.ValueChangedFcn = ...
                @(~,~)app.guarded(@()view.refreshActions());
            view.HeightField.ValueChangedFcn = ...
                @(~,~)app.guarded(@()view.refreshActions());
            view.Reference1Field.ValueChangedFcn = ...
                @(~,~)app.guarded(@()view.refreshActions());
            view.Reference2Field.ValueChangedFcn = ...
                @(~,~)app.guarded(@()view.refreshActions());
            view.button(controls,6,'写真を読み込む',@()view.loadImage());
            view.button(controls,7,'載体輪郭を自動検出',@()view.detectCarrier());
            view.button(controls,8,'載体輪郭を手動修正',@()view.drawCarrier());
            view.button(controls,9,'基準線 2 本を指定',@()view.pickReferences());
            view.AutoScaleButton = view.button(controls,10, ...
                '2 本の距離で尺度を自動設定',@()view.autoScale());
            view.button(controls,11,'四点を指定・再指定',@()view.pickCorners());
            view.RectifyButton = view.button(controls,12, ...
                '四点で透視補正を実行',@()view.rectify());
            view.DatumButton = view.button(controls,13, ...
                '原点とX軸を指定',@()view.pickDatum());
            view.AutoScaleButton.BackgroundColor = [0.12,0.40,0.66];
            view.AutoScaleButton.FontColor = [1,1,1];
            view.RectifyButton.BackgroundColor = [0.12,0.48,0.68];
            view.RectifyButton.FontColor = [1,1,1];
            view.DisplayField = uidropdown(controls, ...
                'Items',{'元画像','正射画像'},'ItemsData',{'Raw','Rectified'}, ...
                'Value','Raw','ValueChangedFcn',@(~,~)app.guarded(@()view.refresh()));
            view.DisplayField.Layout.Row = 14;
            view.DisplayField.Layout.Column = [1,2];
            view.OriginXField = view.numeric(controls,15,'原点 u (px)',300);
            view.OriginYField = view.numeric(controls,16,'原点 v (px)',300);
            view.AxisAngleField = view.numeric(controls,17,'X軸角度 (°)',0);
            view.CarrierLabel = uilabel(controls,'Text','載体: 未検出', ...
                'WordWrap','on');
            view.CarrierLabel.Layout.Row = 18;
            view.CarrierLabel.Layout.Column = [1,2];
            helpLabel = uilabel(controls,'Text', ...
                '四点は実寸が分かる矩形領域に指定。異形の外縁は使いません。', ...
                'WordWrap','on');
            helpLabel.Layout.Row = 19;
            helpLabel.Layout.Column = [1,2];
        end
        function refresh(view)
            item = view.App.currentItem();
            cla(view.Axes);
            if isempty(item) || isempty(item.rawImage)
                title(view.Axes,'写真またはデモを読み込んでください');
                view.CarrierLabel.Text = '載体: 未検出';
                view.PresentedItemID = "";
                view.WidthField.Value = 0;
                view.HeightField.Value = 0;
                view.refreshActions();
                return;
            end
            showRectified = strcmp(view.DisplayField.Value,'Rectified') && ...
                ~isempty(item.rectifiedImage);
            if showRectified
                displayImage = item.rectifiedImage;
            else
                displayImage = item.rawImage;
            end
            if ~view.App.LayerImage.Value
                displayImage = uint8(35*ones(size(displayImage)));
            end
            image(view.Axes,displayImage);
            axis(view.Axes,'image');
            view.Axes.YDir = 'reverse';
            if showRectified
                title(view.Axes,'正射画像と物理基準');
            else
                title(view.Axes,'元画像と校正用の四隅');
            end
            hold(view.Axes,'on');
            if showRectified
                outlineMask = item.carrierMask;
            else
                outlineMask = item.rawCarrierMask;
            end
            if ~isempty(outlineMask)
                boundaries = bwboundaries(outlineMask,'noholes');
                if ~isempty(boundaries)
                    [~,largest] = max(cellfun(@(x)size(x,1),boundaries));
                    boundary = boundaries{largest};
                    plot(view.Axes,boundary(:,2),boundary(:,1), ...
                        'Color',[0.2,0.85,0.35],'LineWidth',1.5);
                end
            end
            corners = item.calibration.movingPtsPx;
            if ~showRectified && size(corners,1) == 4
                plot(view.Axes,[corners(:,1);corners(1,1)], ...
                    [corners(:,2);corners(1,2)],'-o', ...
                    'Color',[0.98,0.65,0.05],'LineWidth',2);
            end
            references = item.calibration.referencePairsPx;
            if ~showRectified && size(references,1) == 4
                plot(view.Axes,references(1:2,1),references(1:2,2), ...
                    '-o','Color',[0.2,0.8,1],'LineWidth',2);
                plot(view.Axes,references(3:4,1),references(3:4,2), ...
                    '-o','Color',[1,0.35,0.65],'LineWidth',2);
            end
            origin = item.calibration.originPx;
            if showRectified
                plot(view.Axes,origin(1),origin(2),'r+', ...
                    'MarkerSize',14,'LineWidth',2);
                if view.App.LayerDatum.Value
                    ui.drawDatumAxes(view.Axes,item.calibration);
                end
                ui.drawScaleBar(view.Axes,item.calibration);
            end
            hold(view.Axes,'off');
            if view.PresentedItemID ~= item.id
                view.PresentedItemID = item.id;
                if item.calibration.isCalibrated || ...
                        ~isempty(item.calibration.movingPtsPx)
                    view.WidthField.Value = item.calibration.widthMM;
                    view.HeightField.Value = item.calibration.heightMM;
                else
                    view.WidthField.Value = 0;
                    view.HeightField.Value = 0;
                end
            elseif item.calibration.isCalibrated
                view.WidthField.Value = item.calibration.widthMM;
                view.HeightField.Value = item.calibration.heightMM;
            end
            view.ResolutionField.Value = item.calibration.pxPerMm;
            view.OriginXField.Value = origin(1);
            view.OriginYField.Value = origin(2);
            view.AxisAngleField.Value = item.calibration.xAxisAngleDeg;
            if ~isempty(item.calibration.referenceDistancesMM)
                view.Reference1Field.Value = item.calibration.referenceDistancesMM(1);
                view.Reference2Field.Value = item.calibration.referenceDistancesMM(2);
            end
            if all(isfinite(item.carrierSizeMM))
                if isfinite(item.calibration.scaleMismatchPct)
                    view.CarrierLabel.Text = sprintf( ...
                        '載体外接寸法: %.1f × %.1f mm | 参照誤差: %.1f%%', ...
                        item.carrierSizeMM,item.calibration.scaleMismatchPct);
                else
                    view.CarrierLabel.Text = sprintf( ...
                        '載体外接寸法: %.1f × %.1f mm | 参照未測定', ...
                        item.carrierSizeMM);
                end
            elseif isempty(item.rawCarrierMask)
                view.CarrierLabel.Text = '載体: 未検出。背景を確認してください。';
            else
                view.CarrierLabel.Text = '載体輪郭を検出済み。尺度設定後に寸法を表示します。';
            end
            view.refreshActions();
        end
        function refreshActions(view)
            item = view.App.currentItem();
            hasImage = ~isempty(item) && ~isempty(item.rawImage);
            canScale = hasImage && size(item.calibration.referencePairsPx,1) == 4 && ...
                view.Reference1Field.Value > 0 && view.Reference2Field.Value > 0;
            canRectify = hasImage && size(item.calibration.movingPtsPx,1) == 4 && ...
                view.WidthField.Value > 0 && view.HeightField.Value > 0;
            view.AutoScaleButton.Enable = matlab.lang.OnOffSwitchState(canScale);
            view.RectifyButton.Enable = matlab.lang.OnOffSwitchState(canRectify);
            view.DatumButton.Enable = matlab.lang.OnOffSwitchState( ...
                hasImage && item.calibration.isCalibrated);
        end
        function loadImage(view)
            item = view.App.currentItem();
            if isempty(item), view.App.addItem(); item = view.App.currentItem(); end
            [name,folder] = uigetfile( ...
                {'*.png;*.jpg;*.jpeg;*.tif;*.tiff','画像ファイル'}, ...
                'HTR 写真を選択');
            if isequal(name,0), return; end
            item.rawImage = view.App.runBusy('HTR 写真を読み込んでいます', ...
                @()imread(fullfile(folder,name)));
            item.rawCarrierMask = [];
            try
                item.rawCarrierMask = vision.detectCarrier(item.rawImage);
            catch exception
                if ~strcmp(exception.identifier,'HTRBench:CarrierNotFound')
                    rethrow(exception);
                end
            end
            item.rectifiedImage = [];
            item.carrierMask = [];
            item.carrierSizeMM = [NaN,NaN];
            item.padMask = [];
            item.wireMask = [];
            item.nonHeatingMask = [];
            item.wireGraph = model.WireGraph();
            item.wireGraphDirty = false;
            item.calibration = model.CalibrationSpec();
            view.PresentedItemID = "";
            view.Reference1Field.Value = 0;
            view.Reference2Field.Value = 0;
            view.DisplayField.Value = 'Raw';
            view.App.refreshAll();
        end
        function detectCarrier(view)
            item = view.requireImage();
            mask = view.App.runBusy('載体輪郭を検出しています', ...
                @()vision.detectCarrier(item.rawImage));
            view.updateCarrier(item,mask);
        end
        function drawCarrier(view)
            item = view.requireImage();
            view.DisplayField.Value = 'Raw';
            view.refresh();
            marker = drawpolygon(view.Axes,'Color',[0.2,0.85,0.35]);
            if size(marker.Position,1) < 3
                delete(marker);
                return;
            end
            mask = poly2mask(marker.Position(:,1),marker.Position(:,2), ...
                size(item.rawImage,1),size(item.rawImage,2));
            delete(marker);
            view.updateCarrier(item,mask);
        end
        function pickReferences(view)
            item = view.requireImage();
            distances = [view.Reference1Field.Value,view.Reference2Field.Value];
            if all(distances > 0)
                calibration = item.calibration;
                calibration.referenceDistancesMM = distances;
                item.calibration = calibration;
            end
            view.DisplayField.Value = 'Raw';
            view.refresh();
            points = zeros(4,2);
            for k = 1:4
                title(view.Axes,sprintf( ...
                    '基準線 %d の端点 %d をクリック (%d/4)', ...
                    ceil(k/2),mod(k-1,2)+1,k));
                marker = drawpoint(view.Axes,'Color',[0.2,0.8,1]);
                points(k,:) = marker.Position;
                delete(marker);
            end
            item.calibration.referencePairsPx = points;
            view.App.refreshAll();
        end
        function pickCorners(view)
            item = view.requireImage();
            dimensionsMM = [view.WidthField.Value,view.HeightField.Value];
            if any(dimensionsMM <= 0)
                error('HTRBench:InvalidCalibration', ...
                    '四点を指定する前に既知矩形の実測幅と高さを入力してください。');
            end
            calibration = item.calibration;
            calibration.widthMM = dimensionsMM(1);
            calibration.heightMM = dimensionsMM(2);
            item.calibration = calibration;
            view.DisplayField.Value = 'Raw';
            view.refresh();
            corners = zeros(4,2);
            for k = 1:4
                title(view.Axes,sprintf( ...
                    '既知矩形の四点 (%d/4): 左上 → 右上 → 右下 → 左下',k));
                marker = drawpoint(view.Axes,'Color',[1,0.55,0]);
                corners(k,:) = marker.Position;
                delete(marker);
            end
            item.calibration.movingPtsPx = corners;
            view.App.refreshAll();
        end
        function autoScale(view)
            item = view.requireImage();
            calibration = item.calibration;
            calibration.method = "scale";
            calibration.referenceDistancesMM = [view.Reference1Field.Value, ...
                view.Reference2Field.Value];
            calibration.pxPerMm = view.ResolutionField.Value;
            view.applyCalibration(item,calibration);
        end
        function pickDatum(view)
            item = view.requireImage();
            if isempty(item.rectifiedImage)
                error('HTRBench:InvalidCalibration', ...
                    '物理基準を指定する前に透視補正を実行してください。');
            end
            view.DisplayField.Value = 'Rectified';
            view.refresh();
            title(view.Axes,'物理原点をクリックしてください');
            originMarker = drawpoint(view.Axes,'Color','r');
            origin = originMarker.Position;
            delete(originMarker);
            title(view.Axes,'物理 X 軸の正方向をクリックしてください');
            axisMarker = drawpoint(view.Axes,'Color','g');
            direction = axisMarker.Position;
            delete(axisMarker);
            if norm(direction-origin) < 1
                error('HTRBench:InvalidCalibration', ...
                    'X 軸の指定点が原点に近すぎます。');
            end
            item.calibration.originPx = origin;
            item.calibration.xAxisAngleDeg = atan2d(-(direction(2)-origin(2)), ...
                direction(1)-origin(1));
            view.App.refreshAll();
        end
        function rectify(view)
            item = view.requireImage();
            calibration = item.calibration;
            calibration.widthMM = view.WidthField.Value;
            calibration.heightMM = view.HeightField.Value;
            calibration.pxPerMm = view.ResolutionField.Value;
            calibration.method = "projective";
            if ~isempty(calibration.referencePairsPx)
                calibration.referenceDistancesMM = [view.Reference1Field.Value, ...
                    view.Reference2Field.Value];
            end
            calibration.originPx = [view.OriginXField.Value,view.OriginYField.Value];
            calibration.xAxisAngleDeg = view.AxisAngleField.Value;
            view.applyCalibration(item,calibration);
        end
    end
    methods (Access = private)
        function updateCarrier(view,item,mask)
            item.rawCarrierMask = logical(mask);
            if item.calibration.isCalibrated
                imageSize = size(item.rectifiedImage);
                if isempty(item.calibration.tform)
                    if ~isequal(size(mask),imageSize(1:2))
                        error('HTRBench:InvalidMask', ...
                            'Carrier mask does not match the demo image.');
                    end
                    item.carrierMask = mask;
                else
                    offset = item.calibration.outputOffsetPx;
                    reference = imref2d(imageSize(1:2), ...
                        [offset(1),offset(1)+imageSize(2)], ...
                        [offset(2),offset(2)+imageSize(1)]);
                    item.carrierMask = imwarp(item.rawCarrierMask, ...
                        item.calibration.tform,'nearest','OutputView',reference);
                end
                item.padMask = item.carrierMask;
                item.carrierSizeMM = view.maskSizeMM( ...
                    item.carrierMask,item.calibration.pxPerMm);
            end
            view.App.refreshAll();
        end
        function applyCalibration(view,item,calibration)
            [rectified,calibration,carrierMask] = view.App.runBusy( ...
                '写真を校正しています',@()vision.rectifyHTRImage( ...
                item.rawImage,calibration,item.rawCarrierMask));
            item.rectifiedImage = rectified;
            item.calibration = calibration;
            item.carrierMask = carrierMask;
            item.carrierSizeMM = view.maskSizeMM( ...
                carrierMask,calibration.pxPerMm);
            item.padMask = carrierMask;
            item.wireMask = [];
            item.nonHeatingMask = [];
            item.wireGraph = model.WireGraph();
            item.wireGraphDirty = false;
            view.DisplayField.Value = 'Rectified';
            view.App.refreshAll();
            if isfinite(calibration.scaleMismatchPct) && ...
                    calibration.scaleMismatchPct > 5 && ...
                    strcmp(view.App.Figure.Visible,'on')
                if string(calibration.method) == "projective"
                    message = sprintf( ...
                        '基準線の誤差が %.1f%% です。四点を再指定してください。', ...
                        calibration.scaleMismatchPct);
                else
                    message = sprintf( ...
                        '2 本の基準線は %.1f%% 不一致です。透視のある写真では四点補正を使用してください。', ...
                        calibration.scaleMismatchPct);
                end
                uialert(view.App.Figure,message,'校正精度を確認');
            end
        end
        function dimensionsMM = maskSizeMM(~,mask,pixelsPerMM)
            dimensionsMM = [NaN,NaN];
            if isempty(mask) || ~any(mask(:)), return; end
            [row,column] = find(mask);
            dimensionsMM = [max(column)-min(column)+1, ...
                max(row)-min(row)+1]/pixelsPerMM;
        end
        function field = numeric(~,layout,row,label,value)
            textLabel = uilabel(layout,'Text',label);
            textLabel.Layout.Row = row;
            textLabel.Layout.Column = 1;
            field = uieditfield(layout,'numeric','Value',value);
            field.Layout.Row = row;
            field.Layout.Column = 2;
        end
        function control = button(view,layout,row,label,callback)
            control = uibutton(layout,'Text',label, ...
                'ButtonPushedFcn',@(~,~)view.App.guarded(callback));
            control.Layout.Row = row;
            control.Layout.Column = [1,2];
        end
        function item = requireImage(view)
            item = view.App.currentItem();
            if isempty(item) || isempty(item.rawImage)
                error('HTRBench:MissingImage', ...
                    '先に画像のある HTR を選択してください。');
            end
        end
    end
end
