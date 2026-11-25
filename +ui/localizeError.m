function message = localizeError(exception)
%LOCALIZEERROR Present common processing errors in Japanese.
original = string(exception.message);
if ~isempty(regexp(char(original),'[ぁ-んァ-ン一-龥]','once'))
    message = char(original);
    return;
end
switch string(exception.identifier)
    case "HTRBench:CarrierNotFound"
        summary = "載体の輪郭を検出できません。背景との明暗差を確認してください。";
    case "HTRBench:MissingToolbox"
        summary = "ONNX 推論には Deep Learning Toolbox が必要です。";
    case "HTRBench:MissingModel"
        summary = "指定した ONNX モデルが見つかりません。";
    case {"HTRBench:MissingImage","HTRBench:InvalidImage"}
        summary = "画像を確認してください。";
    case {"HTRBench:MissingMask","HTRBench:InvalidMask"}
        summary = "発熱線マスクを確認してください。";
    case "HTRBench:InvalidCalibration"
        summary = "校正点と物理寸法を確認してください。";
    case {"HTRBench:InvalidCircuit","HTRBench:NonPositiveResistance"}
        summary = "回路と抵抗の設定を確認してください。";
    case "HTRBench:InvalidROI"
        summary = "ROI の形状と寸法を確認してください。";
    case {"HTRBench:MissingLogger","HTRBench:InvalidLogger"}
        summary = "ロガー CSV の列とデータを確認してください。";
    case {"HTRBench:MissingProject","HTRBench:InvalidProject", ...
            "HTRBench:SchemaVersion"}
        summary = "プロジェクトファイルを確認してください。";
    case {"HTRBench:EmptyWireGraph","HTRBench:InvalidWireGraph"}
        summary = "発熱線のトポロジーを確認してください。";
    case {"HTRBench:InvalidComparison","HTRBench:EmptyComparison"}
        summary = "比較対象と比較条件を確認してください。";
    case "HTRBench:MissingTrainingData"
        summary = "学習用パッチには正射画像と修正済みマスクが必要です。";
    otherwise
        summary = "処理に失敗しました。";
end
message = char(summary + newline + "詳細: " + original);
end
