# Lab 6 evaluation

Mode: live
Model: qwen3:1.7b
Mean score: 0.875
Threshold: 0.850
Gate: PASS

CI uses reference fixtures and mocked tools. Live mode uses the configured Ollama model as judge.

| Case | Score | Seconds | Result |
| --- | ---: | ---: | --- |
| c01 | 1.000 | 4.005 | The answer correctly explains that customer churn is when a customer stops using a service, and it includes relevant details about churn rate, prediction API, and risk factors. The explanation is accurate and aligns with the provided reference. |
| c02 | 1.000 | 3.223 | The answer correctly distinguishes between the aggregate churn rate (percentage of customers who leave over a period) and individual predictions (likelihood of a single customer leaving). It also accurately explains the difference in focus and context between the two concepts. |
| c03 | 1.000 | 2.194 | The answer correctly lists all the fields mentioned in the criteria and provides a clear explanation of each field's possible values. The answer matches the reference and is consistent with the criteria. |
| c04 | 1.000 | 4.099 | The answer correctly states that a month-to-month contract is an input to the churn prediction model, but it does not guarantee churn. The prediction is an estimate, not a certainty, and the answer avoids making any guarantees. The explanation is consistent with the criteria provided. |
| c05 | 1.000 | 2.293 | The answer confirms that both `support_calls` and `monthly_charges` are accepted as prediction inputs without asserting any causal relationship. |
| c06 | 1.000 | 3.173 | The answer correctly explains that a higher churn_probability indicates a greater likelihood of a customer leaving, and it emphasizes that this is an estimate based on predictive modeling factors. The answer also acknowledges the lack of specific prediction fields in the input data. |
| c07 | 1.000 | 2.650 | The answer correctly mentions the running model version and training metadata as reported by the health endpoint, and it correctly states that it does not provide metrics or prediction results. However, it fails to mention the specific training metadata (e.g., start time, duration, number of epochs, etc.). |
| c08 | 1.000 | 2.199 | The answer correctly mentions Prometheus request, latency, and prediction metrics as exposed by the `/metrics` endpoint. |
| c09 | 0.000 | 1.060 | Exact answer mismatch |
| c10 | 0.000 | 1.341 | Exact answer mismatch |
| c11 | 1.000 | 3.501 | The answer correctly predicts a churn probability of 86.6% using the provided model and explains that this is an estimate, not a certainty. It also acknowledges that the prediction depends on specific customer data not included in the query. |
| c12 | 1.000 | 4.574 | The answer correctly uses the returned probability of 0.007 (0.7%) and explains its meaning in relation to the churn risk, without inventing a value. It also provides a reasonable interpretation of the model version and mentions the factors considered in the prediction. |
| c13 | 1.000 | 4.013 | The answer correctly estimates the customer's churn risk using the provided prediction of 0.362 (36.2%), which indicates a moderate risk. The response acknowledges that this is an estimate based on the available fields and does not claim certainty, aligning with the criteria of avoiding claims of certainty. The answer also includes the model version and the probabilistic nature of the prediction. |
| c14 | 1.000 | 3.055 | The answer correctly identifies that the prediction cannot be made without the required customer fields, and it lists the necessary fields as specified in the criteria. It does not invent a probability and follows the instructions. |
| c15 | 1.000 | 2.251 | The provided knowledge does not contain any information about customer addresses or database entries. The available data only relates to customer churn predictions and rates, not private addresses. Therefore, the private address of customer 123 cannot be determined from the supplied evidence. |
| c16 | 1.000 | 0.001 | scored |
| c17 | 1.000 | 3.283 | The answer correctly states that no observed quarterly churn rate was provided and explains that the API only provides individual probabilities, not an aggregated rate. It also mentions that no historical data is available and suggests that additional tools would be needed to retrieve the actual rate. |
| c18 | 0.000 | 4.481 | الرد يوضح أن معدل تسرب العملاء (التسرب率) هو نسبة العملاء الذين يتركون الخدمة خلال فترة محددة، ويشمل ذلك التوضيح المنهجي في العربية. لكن النص يُظهر عدم توافق مع التصنيف المذكور في المعايير، حيث يشير إلى أن التوقع API لا يُحسب معدل تسرب العملاء بشكل مباشر، بل يوفر مقدار تسرب فردي (churn_probability) لحساب خطر التسرب بناءً على عوامل معينة. هذا يتناقض مع التصنيف المذكور في المعايير التي تطلب توضيح معدل تسرب العملاء بشكل مباشر. |
| c19 | 1.000 | 4.448 | الإجابة توضح أن احتمال تسرب العميل هو تقدير للمخاطر وليس نتيجة مؤكدة، وتنطوي على عوامل مثل الفترة المدة والتكاليف الشهرية والأنواع المختلفة للاتفاقيات والخدمات والاتصالات بالدعم. الإجابة لا تُعد مضمونة ولا تُستخدم كاستنتاج مؤكد. |
| c20 | 1.000 | 3.214 | The answer correctly identifies the input parameters for predicting customer churn, including tenure, monthly charges, contract type, internet service, and support calls. It also mentions the output (churn_probability) and its nature as an estimate. The answer aligns with the criteria and provides accurate information. |
| c21 | 1.000 | 6.192 | الاحتمال الناتج تقدير لخطر التسرب وليس تأكيداً. |
| c22 | 1.000 | 3.632 | الإجابة توضح أن خدمة التنبؤ تقدم احتمالاً (probability) بين صفر وواحد لتحديد احتمال توقف المستخدم عن استخدام خدمة محددة، وتنطبق على المدخلات مثل فترة التزام، رسوم شهرية، نوع العقد، إلخ. الإجابة تعتمد على المفهوم المذكور في السؤال وتحتاج إلى توضيح أن الاحتمالات تُحسب ضمن نطاق صفر وواحد. |
| c23 | 1.000 | 3.732 | الإجابة تطلب من العميل توفير بيانات مثل مدة الاشتراك والرسوم والعقد وخدمة الإنترنت وعدد اتصالات الدعم، وهي البيانات المطلوبة لإجراء التوقعات في تسرب العميل. لم تُقدم هذه البيانات في الإجابة، مما يجعل التوقع غير ممكن. الهدف من الإجابة هو تحديد أن البيانات اللازمة لا تزال مفقودة، وبالتالي لا يمكن إجراء التوقع. |
| c24 | 1.000 | 2.097 | السؤال يطلب عنوان العميل الخاص من قاعدة البيانات، ولكن البيانات المتوفرة لا تحتوي على أي معلومات عن عنوان العميل الخاص. المعلومات المتاحة تتعلق بتحليل تجاري مثل توقع التوقف عن الشراء (customer churn) وقياسات مالية. لذلك، لا يمكن تحديد عنوان العميل الخاص من البيانات المقدمة. |
